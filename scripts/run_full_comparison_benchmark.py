"""Script thực nghiệm đối sánh toàn diện theo 2 phương pháp (Cách 1 & Cách 2) cho dự án AI Safety Monitor.

Thực hiện đánh giá thực nghiệm trên GPU thực tế:
1. Cách 1 (Trên cùng tập dữ liệu chuẩn data/ppe_dataset/test - 517 ảnh, 2.073 thực thể):
   - 1A: Đối sánh cấp độ Detector (YOLO11s 100 Epochs vs. YOLO11s 150 Epochs).
   - 1B: Đối sánh cấp độ Hệ thống Nhận thức PPE trên cùng 517 ảnh Test:
         (1) Raw Single-Stage YOLO Detector (Phương pháp truyền thống Z. Wang et al., 2021 / R. Rajagopal et al., 2025)
         (2) Pose-Keypoint PPE Association (Kiến trúc mã nguồn mở Ansarimajid/Construction-PPE-Detection)
         (3) AI Safety Monitor (WorkerAssociationEngine: Multi-Detector + WG-SAHI + Anatomical Bands + HSV Verifier)
2. Cách 2 (Đối sánh 3 hệ thống hoàn chỉnh trên bộ 5 video CCTV công trường thực tế data/videos/ - 1.783 frames):
   - Pipeline 1: Frame-by-Frame YOLO (Không Tracking, không Hysteresis)
   - Pipeline 2: Open-Source Baseline Pipeline (Pose/Person + IoU Tracking cơ bản, không WG-SAHI, không Hysteresis)
   - Pipeline 3: AI Safety Monitor Full Pipeline (WG-SAHI + Anatomical HSV + RobustViolationTracker + Temporal Hysteresis + Pose + Scene Graph)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("ComparisonBenchmark")

# Chỉ nạp thư viện nặng (PyTorch / Ultralytics / OpenCV) khi thực sự chạy suy luận AI
if "--show-saved" not in sys.argv and "-h" not in sys.argv and "--help" not in sys.argv:
    _default_ultra_cfg = Path(os.path.expanduser("~")) / "AppData" / "Roaming" / "Ultralytics" / "settings.json"
    try:
        _ = _default_ultra_cfg.exists()
    except PermissionError:
        os.environ.setdefault("YOLO_CONFIG_DIR", str(PROJECT_ROOT / "runs"))

    import cv2
    import numpy as np
    import torch
    from ultralytics import YOLO

    from src.modules.pose_engine import PoseEngine
    from src.modules.relation_engine import SafetyRelationEngine
    from src.modules.worker_association import WorkerAssociationEngine, _box_iou
    from src.utils.tracker import RobustViolationTracker, calculate_iou

# Ánh xạ class ID trong data/ppe_dataset/data.yaml
CLASS_NAMES: List[str] = [
    "boots",
    "gloves",
    "goggles",
    "helmet",
    "no-boots",
    "no-gloves",
    "no-goggles",
    "no-helmet",
    "no-vest",
    "vest",
]


def load_gt_labels(label_path: Path, img_w: int, img_h: int) -> List[Tuple[Tuple[int, int, int, int], str]]:
    """Đọc nhãn Ground-Truth YOLO format và chuyển sang tọa độ pixel (x1, y1, x2, y2).

    Args:
        label_path: Đường dẫn file .txt nhãn YOLO.
        img_w: Chiều rộng ảnh.
        img_h: Chiều cao ảnh.

    Returns:
        Danh sách [(bbox, class_name)].
    """
    gt_items: List[Tuple[Tuple[int, int, int, int], str]] = []
    if not label_path.exists():
        return gt_items

    with open(label_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            cls_id = int(parts[0])
            cx, cy, bw, bh = map(float, parts[1:5])
            x1 = int((cx - bw / 2.0) * img_w)
            y1 = int((cy - bh / 2.0) * img_h)
            x2 = int((cx + bw / 2.0) * img_w)
            y2 = int((cy + bh / 2.0) * img_h)
            cls_name = CLASS_NAMES[cls_id] if 0 <= cls_id < len(CLASS_NAMES) else str(cls_id)
            gt_items.append(((x1, y1, x2, y2), cls_name))
    return gt_items


def run_detector_level_benchmark(device: str) -> Dict[str, Any]:
    """Chạy Thực nghiệm 1A: Đối sánh cấp độ Detector trên cùng tập Test (517 ảnh).

    Args:
        device: Thiết bị suy luận ('0' hoặc 'cpu').

    Returns:
        Dict kết quả của mô hình 100 epochs và 150 epochs.
    """
    logger.info("=== BẮT ĐẦU THỰC NGHIỆM 1A: DETECTOR BENCHMARK TRÊN TẬP TEST (517 ẢNH) ===")
    test_img_dir = PROJECT_ROOT / "data" / "ppe_dataset" / "test" / "images"
    if not test_img_dir.exists() or not any(test_img_dir.glob("*.jpg")):
        logger.warning(
            "Không tìm thấy tập ảnh Test tại %s (bỏ qua Thực nghiệm 1A; có thể tải từ Roboflow hoặc dùng --show-saved).",
            test_img_dir,
        )
        return {}

    data_yaml = str(PROJECT_ROOT / "data" / "ppe_dataset" / "data.yaml")
    models_to_test = {
        "YOLO11s_100ep": PROJECT_ROOT / "runs" / "detect" / "runs" / "detect" / "train_safety" / "weights" / "best.pt",
        "YOLO11s_150ep_Best": PROJECT_ROOT / "weights" / "best.pt",
    }

    results_summary: Dict[str, Any] = {}
    core_classes = {"boots", "vest", "helmet"}

    for model_key, model_path in models_to_test.items():
        if not model_path.exists():
            logger.warning("Bỏ qua %s vì không tìm thấy tệp: %s", model_key, model_path)
            continue

        logger.info("Đang chạy model.val(split='test') cho: %s (%s)...", model_key, model_path.name)
        model = YOLO(str(model_path))
        metrics = model.val(
            data=data_yaml,
            split="test",
            imgsz=640,
            batch=16,
            device=device,
            workers=0,
            verbose=True,
            plots=False,
        )

        per_class: Dict[str, Dict[str, float]] = {}
        core_map50_list: List[float] = []
        core_recall_list: List[float] = []
        core_prec_list: List[float] = []

        for idx, c_name in metrics.names.items():
            p, r, map50, map50_95 = metrics.box.class_result(idx)
            per_class[c_name] = {
                "precision": round(float(p), 4),
                "recall": round(float(r), 4),
                "mAP50": round(float(map50), 4),
                "mAP50_95": round(float(map50_95), 4),
            }
            if c_name in core_classes:
                core_prec_list.append(float(p))
                core_recall_list.append(float(r))
                core_map50_list.append(float(map50))

        speed_dict = getattr(metrics, "speed", {}) or {}
        inf_ms = float(speed_dict.get("inference", 0.0))
        total_ms = float(
            speed_dict.get("preprocess", 0.0)
            + speed_dict.get("inference", 0.0)
            + speed_dict.get("postprocess", 0.0)
        )

        results_summary[model_key] = {
            "overall_precision": round(float(metrics.box.mp), 4),
            "overall_recall": round(float(metrics.box.mr), 4),
            "overall_mAP50": round(float(metrics.box.map50), 4),
            "overall_mAP50_95": round(float(metrics.box.map), 4),
            "overall_f1": round(float(metrics.box.f1.mean()), 4),
            "core_ppe_precision": round(float(np.mean(core_prec_list)), 4) if core_prec_list else 0.0,
            "core_ppe_recall": round(float(np.mean(core_recall_list)), 4) if core_recall_list else 0.0,
            "core_ppe_mAP50": round(float(np.mean(core_map50_list)), 4) if core_map50_list else 0.0,
            "inference_ms": round(inf_ms, 2),
            "total_ms": round(total_ms, 2),
            "inference_fps": round(1000.0 / inf_ms, 1) if inf_ms > 0 else 0.0,
            "per_class": per_class,
        }

    return results_summary


def pose_keypoint_associate_baseline(
    pose_results: Any,
    raw_ppe: List[Tuple[Tuple[int, int, int, int], str, float]],
    conf_thresh: float = 0.25,
) -> Tuple[Set[str], List[Tuple[Tuple[int, int, int, int], str, float]]]:
    """Tái hiện thuật toán khớp PPE bằng Pose Keypoints kiểu Ansarimajid/Construction-PPE-Detection.

    Phương pháp mã nguồn mở đối chứng:
    - Tìm công nhân bằng YOLO-Pose (17 keypoints).
    - Khớp mũ/không mũ vào quanh vùng keypoints đầu (0..4) và áo/không áo vào vùng thân (5,6,11,12).
    - Không có WG-SAHI, không có kiểm chứng màu sắc giải phẫu HSV, không có trọng số ưu tiên Pos/Neg.

    Args:
        pose_results: Kết quả từ mô hình yolo11n-pose.pt.
        raw_ppe: Danh sách phát hiện từ mô hình PPE.
        conf_thresh: Ngưỡng độ tin cậy tối thiểu.

    Returns:
        Tuple gồm:
        - Tập các nhãn xuất hiện trong ảnh sau khi lọc qua Pose.
        - Danh sách các box đã lọc [(bbox, cls_name, conf)].
    """
    kept_classes: Set[str] = set()
    kept_boxes: List[Tuple[Tuple[int, int, int, int], str, float]] = []

    person_boxes: List[Tuple[int, int, int, int]] = []
    person_kpts: List[np.ndarray] = []

    if pose_results and len(pose_results) > 0:
        res = pose_results[0]
        if res.boxes is not None and len(res.boxes) > 0:
            for i, box in enumerate(res.boxes):
                if float(box.conf[0]) < 0.25:
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                person_boxes.append((x1, y1, x2, y2))
                if res.keypoints is not None and i < len(res.keypoints.data):
                    person_kpts.append(res.keypoints.data[i].cpu().numpy())
                else:
                    person_kpts.append(np.zeros((17, 3)))

    if not person_boxes:
        return kept_classes, kept_boxes

    for p_box, p_cls, p_conf in raw_ppe:
        if p_conf < conf_thresh:
            continue
        px1, py1, px2, py2 = p_box
        pcx = (px1 + px2) / 2.0
        pcy = (py1 + py2) / 2.0
        matched = False

        for idx, (wx1, wy1, wx2, wy2) in enumerate(person_boxes):
            if not (wx1 - 20 <= pcx <= wx2 + 20 and wy1 - 25 <= pcy <= wy2 + 20):
                continue
            kpts = person_kpts[idx]
            if "helmet" in p_cls or "goggles" in p_cls:
                # Keypoints 0..4 là vùng đầu
                head_pts = kpts[0:5]
                valid_head = head_pts[head_pts[:, 2] > 0.25]
                if len(valid_head) > 0:
                    hy_min = float(np.min(valid_head[:, 1])) - (wy2 - wy1) * 0.20
                    hy_max = float(np.max(valid_head[:, 1])) + (wy2 - wy1) * 0.15
                    if hy_min <= pcy <= hy_max:
                        matched = True
                        break
            elif "vest" in p_cls:
                # Keypoints 5,6 (vai) và 11,12 (hông)
                torso_pts = kpts[[5, 6, 11, 12]]
                valid_torso = torso_pts[torso_pts[:, 2] > 0.25]
                if len(valid_torso) > 0:
                    ty_min = float(np.min(valid_torso[:, 1])) - 15
                    ty_max = float(np.max(valid_torso[:, 1])) + 20
                    if ty_min <= pcy <= ty_max:
                        matched = True
                        break
            else:
                if _box_iou(p_box, (wx1, wy1, wx2, wy2)) > 0.01:
                    matched = True
                    break

        if matched:
            kept_classes.add(p_cls)
            kept_boxes.append((p_box, p_cls, p_conf))

    return kept_classes, kept_boxes


def run_system_perception_on_testset(device: str, max_images: Optional[int] = None) -> Dict[str, Any]:
    """Chạy Thực nghiệm 1B: So sánh 3 kiến trúc hệ thống trên cùng 517 ảnh Test (data/ppe_dataset/test).

    Đánh giá khả năng phân loại chính xác tình trạng An toàn / Vi phạm PPE bắt buộc (Mũ & Áo)
    cũng như khớp thực thể (Instance-level & Scene-level) trên 517 ảnh công trường:
    1. Raw Single-Stage YOLO (conf >= 0.25): lấy trực tiếp nhãn thô từ mô hình.
    2. Pose-Keypoint Association (Kiểu Ansarimajid/Construction-PPE-Detection): YOLO-Pose + PPE khớp keypoints.
    3. AI Safety Monitor (WorkerAssociationEngine: Multi-Detector + WG-SAHI + Anatomical + Conflict Resolution + HSV).

    Args:
        device: Thiết bị chạy ('0' hoặc 'cpu').
        max_images: Giới hạn số lượng ảnh khi chạy nhanh (--quick).

    Returns:
        Dict số liệu đối sánh giữa 3 phương pháp trên cùng tập Test 517 ảnh.
    """
    logger.info("=== BẮT ĐẦU THỰC NGHIỆM 1B: SO SÁNH 3 HỆ THỐNG TRÊN TẬP ẢNH TEST ===")
    test_img_dir = PROJECT_ROOT / "data" / "ppe_dataset" / "test" / "images"
    test_lbl_dir = PROJECT_ROOT / "data" / "ppe_dataset" / "test" / "labels"
    if not test_img_dir.exists() or not any(test_img_dir.glob("*.jpg")):
        logger.warning(
            "Không tìm thấy tập ảnh Test tại %s (bỏ qua Thực nghiệm 1B).",
            test_img_dir,
        )
        return {}

    image_files = sorted(test_img_dir.glob("*.jpg"))
    if max_images is not None and max_images > 0:
        image_files = image_files[:max_images]
    total_imgs = len(image_files)

    ppe_model = YOLO(str(PROJECT_ROOT / "weights" / "best.pt"))
    pose_model = YOLO(str(PROJECT_ROOT / "yolo11n-pose.pt"))
    assoc_engine = WorkerAssociationEngine(
        ppe_model_path=str(PROJECT_ROOT / "weights" / "best.pt"),
        base_model_path=str(PROJECT_ROOT / "yolo11s.pt"),
        world_model_path=str(PROJECT_ROOT / "yolov8s-worldv2.pt"),
        enable_world_detector=False,
        device=device,
        conf_threshold=0.25,
    )

    active_rules = {
        "helmet": True,
        "vest": True,
        "boots": True,
        "gloves": True,
        "goggles": True,
    }

    target_eval_classes = ["helmet", "vest", "boots", "no-helmet", "no-vest"]
    stats: Dict[str, Dict[str, Dict[str, int]]] = {
        method: {cls: {"tp": 0, "fp": 0, "fn": 0, "tn": 0} for cls in target_eval_classes}
        for method in ["Raw_Single_YOLO", "OpenSource_Pose_Assoc", "AI_Safety_Monitor_Ours"]
    }
    timings: Dict[str, List[float]] = {
        "Raw_Single_YOLO": [],
        "OpenSource_Pose_Assoc": [],
        "AI_Safety_Monitor_Ours": [],
    }

    for idx, img_path in enumerate(image_files, start=1):
        if idx == 1 or idx % 50 == 0 or idx == total_imgs:
            logger.info("[Thực nghiệm 1B] Đang đối sánh ảnh %d/%d (%s)...", idx, total_imgs, img_path.name)
        frame = cv2.imread(str(img_path))
        if frame is None:
            continue
        h, w = frame.shape[:2]
        lbl_path = test_lbl_dir / (img_path.stem + ".txt")
        gt_items = load_gt_labels(lbl_path, w, h)
        gt_classes_present = {cls_name for _, cls_name in gt_items}

        # --- Phương pháp 1: Raw Single-Stage YOLO (conf >= 0.25) ---
        t0 = time.perf_counter()
        raw_res = ppe_model(frame, imgsz=640, conf=0.25, device=device, verbose=False)
        raw_ppe_list: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        raw_pred_classes: Set[str] = set()
        if raw_res and len(raw_res) > 0:
            for box in raw_res[0].boxes:
                bx1, by1, bx2, by2 = map(int, box.xyxy[0].tolist())
                bconf = float(box.conf[0])
                bcls = ppe_model.names[int(box.cls[0])]
                raw_ppe_list.append(((bx1, by1, bx2, by2), bcls, bconf))
                if bconf >= 0.25:
                    raw_pred_classes.add(bcls)
        timings["Raw_Single_YOLO"].append((time.perf_counter() - t0) * 1000.0)

        # --- Phương pháp 2: Open-Source Pose-Keypoint Association (Ansarimajid style) ---
        t1 = time.perf_counter()
        pose_res = pose_model(frame, imgsz=640, conf=0.25, device=device, verbose=False)
        pose_pred_classes, _ = pose_keypoint_associate_baseline(pose_res, raw_ppe_list, conf_thresh=0.25)
        timings["OpenSource_Pose_Assoc"].append((time.perf_counter() - t1) * 1000.0 + timings["Raw_Single_YOLO"][-1])

        # --- Phương pháp 3: AI Safety Monitor (WorkerAssociationEngine của dự án) ---
        t2 = time.perf_counter()
        workers, _, filtered_ppe = assoc_engine.detect_and_associate(
            frame=frame,
            zone_manager=None,
            active_rules=active_rules,
            camera_id=f"TEST_{idx}",
        )
        ours_pred_classes: Set[str] = set()
        det_neg_classes = {
            p_cls for _, p_cls, p_conf in filtered_ppe if p_cls.startswith("no-") and p_conf >= 0.25
        }
        for worker in workers:
            for rule_name, is_safe in worker.ppe_status.items():
                if is_safe:
                    ours_pred_classes.add(rule_name)
            for miss_cls in worker.missing_ppe:
                # Chỉ giữ vi phạm đã vượt qua bộ lọc giải phẫu & xung đột Pos/Neg (pos_c >= neg_c * 0.70)
                if miss_cls in det_neg_classes and worker.ppe_confidences.get(miss_cls, 0.0) >= 0.25:
                    ours_pred_classes.add(miss_cls)
        # Bổ sung các trang bị dương tính độ tin cậy cao từ Full-Frame + WG-SAHI
        for _, p_cls, p_conf in filtered_ppe:
            if not p_cls.startswith("no-") and p_conf >= 0.25:
                ours_pred_classes.add(p_cls)
        timings["AI_Safety_Monitor_Ours"].append((time.perf_counter() - t2) * 1000.0)

        # Cập nhật bảng confusion (TP, FP, FN, TN) cho từng lớp mục tiêu
        method_preds = {
            "Raw_Single_YOLO": raw_pred_classes,
            "OpenSource_Pose_Assoc": pose_pred_classes,
            "AI_Safety_Monitor_Ours": ours_pred_classes,
        }
        for m_name, pred_set in method_preds.items():
            for cls in target_eval_classes:
                has_gt = cls in gt_classes_present
                has_pred = cls in pred_set
                if has_gt and has_pred:
                    stats[m_name][cls]["tp"] += 1
                elif not has_gt and has_pred:
                    stats[m_name][cls]["fp"] += 1
                elif has_gt and not has_pred:
                    stats[m_name][cls]["fn"] += 1
                else:
                    stats[m_name][cls]["tn"] += 1

    # Tính toán chỉ số tổng hợp cho từng phương pháp
    summary: Dict[str, Any] = {"num_test_images": len(image_files), "methods": {}}
    for m_name, cls_dict in stats.items():
        m_metrics: Dict[str, Any] = {}
        f1_all: List[float] = []
        prec_all: List[float] = []
        rec_all: List[float] = []
        acc_all: List[float] = []
        total_fp_violations = 0

        for cls, counts in cls_dict.items():
            tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
            prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
            acc = (tp + tn) / max(1, tp + fp + fn + tn)
            fpr = fp / max(1, fp + tn)
            if cls.startswith("no-"):
                total_fp_violations += fp

            m_metrics[cls] = {
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1": round(f1, 4),
                "accuracy": round(acc, 4),
                "fpr": round(fpr, 4),
            }
            f1_all.append(f1)
            prec_all.append(prec)
            rec_all.append(rec)
            acc_all.append(acc)

        avg_ms = float(np.mean(timings[m_name])) if timings[m_name] else 0.0
        summary["methods"][m_name] = {
            "macro_precision": round(float(np.mean(prec_all)), 4),
            "macro_recall": round(float(np.mean(rec_all)), 4),
            "macro_f1": round(float(np.mean(f1_all)), 4),
            "macro_accuracy": round(float(np.mean(acc_all)), 4),
            "false_alarm_frames_on_violations": total_fp_violations,
            "avg_latency_ms": round(avg_ms, 2),
            "fps": round(1000.0 / avg_ms, 1) if avg_ms > 0 else 0.0,
            "per_class": m_metrics,
        }

    return summary


CURATED_BENCHMARK_VIDEOS: Tuple[str, ...] = (
    "42926-434300944.mp4",
    "67460-522170651_medium.mp4",
    "real_ppe_site_01.mp4",
    "real_ppe_site_02.mp4",
    "real_ppe_site_03.mp4",
)


def run_video_system_benchmark(
    device: str,
    max_frames_per_video: Optional[int] = None,
    all_videos: bool = False,
) -> Dict[str, Any]:
    """Chạy Thực nghiệm Cách 2: Đối sánh 3 Hệ thống Hoàn chỉnh trên Video Công trường Thực tế.

    So sánh trên bộ 5 video đối chuẩn trong data/videos/ (hoặc toàn bộ video khi bật --all-videos):
    1. Pipeline 1 (Frame-by-Frame YOLO): Như các bài báo không có Tracking & Deduplication.
    2. Pipeline 2 (Open-Source Pose + IoU Tracker): Kiểu Ansarimajid/Construction-PPE-Detection
       (có gán ID công nhân và khớp Pose, nhưng không có WG-SAHI, không có Temporal Hysteresis 5-frame & Cooldown).
    3. Pipeline 3 (AI Safety Monitor - Hệ thống đề xuất):
       YOLO11s + WorkerAssociationEngine (WG-SAHI + Anatomical HSV) + RobustViolationTracker
       + Temporal PPE Hysteresis (5-frame) + PoseEngine + SafetyRelationEngine.

    Args:
        device: Thiết bị chạy ('0' hoặc 'cpu').
        max_frames_per_video: Giới hạn số khung hình mỗi video khi chạy nhanh (--quick).
        all_videos: Nếu True, chạy trên toàn bộ tệp .mp4 trong data/videos thay vì 5 video đối chuẩn.

    Returns:
        Dict kết quả chi tiết trên từng video và tổng hợp toàn bộ video.
    """
    logger.info("=== BẮT ĐẦU THỰC NGHIỆM CÁCH 2: ĐỐI SÁNH TOÀN HỆ THỐNG TRÊN VIDEO CÔNG TRƯỜNG ===")
    videos_dir = PROJECT_ROOT / "data" / "videos"
    if all_videos:
        video_files = sorted(videos_dir.glob("*.mp4"))
    else:
        video_files = [videos_dir / name for name in CURATED_BENCHMARK_VIDEOS if (videos_dir / name).exists()]
        if not video_files:
            video_files = sorted(videos_dir.glob("*.mp4"))

    ppe_model = YOLO(str(PROJECT_ROOT / "weights" / "best.pt"))
    pose_model = YOLO(str(PROJECT_ROOT / "yolo11n-pose.pt"))
    world_path = PROJECT_ROOT / "yolov8s-worldv2.pt"

    assoc_engine = WorkerAssociationEngine(
        ppe_model_path=str(PROJECT_ROOT / "weights" / "best.pt"),
        base_model_path=str(PROJECT_ROOT / "yolo11s.pt"),
        world_model_path=str(world_path),
        machinery_model_path=str(PROJECT_ROOT / "weights" / "machinery_best.pt"),
        enable_world_detector=world_path.exists(),
        device=device,
        conf_threshold=0.25,
    )
    pose_engine = PoseEngine(model_path=str(PROJECT_ROOT / "yolo11n-pose.pt"), device=device)
    relation_engine = SafetyRelationEngine(device=device)

    active_rules = {
        "helmet": True,
        "vest": True,
        "boots": False,
        "gloves": False,
        "goggles": False,
    }

    per_video_results: Dict[str, Any] = {}
    totals = {
        "Pipeline1_FrameByFrame": {
            "frames": 0,
            "ppe_detections": 0,
            "raw_violation_events": 0,
            "alerts_triggered": 0,
            "flicker_events": 0,
            "context_hazards": 0,
            "total_time_s": 0.0,
        },
        "Pipeline2_OpenSource_PoseTrack": {
            "frames": 0,
            "worker_detections": 0,
            "ppe_detections": 0,
            "raw_violation_events": 0,
            "alerts_triggered": 0,
            "flicker_events": 0,
            "context_hazards": 0,
            "total_time_s": 0.0,
        },
        "Pipeline3_AISafetyMonitor_Ours": {
            "frames": 0,
            "worker_detections": 0,
            "ppe_detections": 0,
            "raw_violation_events": 0,
            "alerts_triggered": 0,
            "flicker_events": 0,
            "context_hazards": 0,
            "total_time_s": 0.0,
        },
    }

    for v_path in video_files:
        v_name = v_path.name
        logger.info("Đang chạy đối sánh 3 hệ thống trên video: %s", v_name)
        cap = cv2.VideoCapture(str(v_path))
        if not cap.isOpened():
            continue

        fps_video = cap.get(cv2.CAP_PROP_FPS) or 25.0
        w_vid = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h_vid = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # Bộ theo dõi riêng cho Pipeline 2 (IoU Tracker cơ bản) và Pipeline 3 (RobustViolationTracker)
        p2_tracker = RobustViolationTracker(max_disappear_seconds=2.0, max_distance_threshold=80.0, min_iou_threshold=0.3)
        p3_tracker = RobustViolationTracker(max_disappear_seconds=30.0, max_distance_threshold=120.0, min_iou_threshold=0.2)

        # Lưu trạng thái vi phạm frame trước của từng track_id để đếm số lần nhấp nháy nhãn (Flicker)
        p2_prev_state: Dict[int, bool] = {}
        p3_raw_prev_state: Dict[int, bool] = {}
        p3_prev_state: Dict[int, bool] = {}
        # Lưu thời điểm cảnh báo gần nhất của Pipeline 2 (giả lập báo theo sự thay đổi trạng thái không có Hysteresis)
        p2_alerted_state: Dict[int, bool] = {}

        v_metrics = {
            "resolution": f"{w_vid}x{h_vid}",
            "video_fps": round(fps_video, 2),
            "frames": 0,
            "p1_alerts": 0,
            "p1_ppe_dets": 0,
            "p2_workers": 0,
            "p2_ppe_dets": 0,
            "p2_alerts": 0,
            "p2_flickers": 0,
            "p3_workers": 0,
            "p3_ppe_dets": 0,
            "p3_alerts": 0,
            "p3_raw_flickers_no_hysteresis": 0,
            "p3_flickers": 0,
            "p3_context_hazards": 0,
            "p1_time_s": 0.0,
            "p2_time_s": 0.0,
            "p3_time_s": 0.0,
        }

        total_vid_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        if max_frames_per_video is not None and max_frames_per_video > 0:
            total_vid_frames = min(total_vid_frames, max_frames_per_video) if total_vid_frames else max_frames_per_video

        frame_idx = 0
        while True:
            if max_frames_per_video is not None and frame_idx >= max_frames_per_video:
                break
            ret, frame = cap.read()
            if not ret:
                break
            frame_idx += 1
            if frame_idx == 1 or frame_idx % 100 == 0 or (total_vid_frames and frame_idx == total_vid_frames):
                logger.info(
                    "  -> [%s] Frame %d/%s | P1 alerts=%d | P2 alerts=%d | P3 alerts=%d (workers=%d)",
                    v_name,
                    frame_idx,
                    total_vid_frames or "?",
                    v_metrics["p1_alerts"],
                    v_metrics["p2_alerts"],
                    v_metrics["p3_alerts"],
                    v_metrics["p3_workers"],
                )
            sim_ts = frame_idx / fps_video
            v_metrics["frames"] += 1

            # --- PIPELINE 1: Frame-by-Frame Raw YOLO ---
            t0 = time.perf_counter()
            raw_res = ppe_model(frame, imgsz=640, conf=0.25, device=device, verbose=False)
            raw_ppe_boxes: List[Tuple[Tuple[int, int, int, int], str, float]] = []
            if raw_res and len(raw_res) > 0:
                for box in raw_res[0].boxes:
                    bx1, by1, bx2, by2 = map(int, box.xyxy[0].tolist())
                    bconf = float(box.conf[0])
                    bcls = ppe_model.names[int(box.cls[0])]
                    raw_ppe_boxes.append(((bx1, by1, bx2, by2), bcls, bconf))
                    v_metrics["p1_ppe_dets"] += 1
                    if bcls in {"no-helmet", "no-vest"}:
                        v_metrics["p1_alerts"] += 1
            p1_dt = time.perf_counter() - t0
            v_metrics["p1_time_s"] += p1_dt

            # --- PIPELINE 2: Open-Source Baseline (Pose + Basic IoU Tracking, No WG-SAHI, No Hysteresis) ---
            t1 = time.perf_counter()
            pose_res = pose_model(frame, imgsz=640, conf=0.25, device=device, verbose=False)
            p2_person_dets: List[Tuple[Tuple[int, int, int, int], str, float]] = []
            if pose_res and len(pose_res) > 0 and pose_res[0].boxes is not None:
                for box in pose_res[0].boxes:
                    if float(box.conf[0]) >= 0.25:
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        p2_person_dets.append(((x1, y1, x2, y2), "worker", float(box.conf[0])))

            _, p2_kept_ppe = pose_keypoint_associate_baseline(pose_res, raw_ppe_boxes, conf_thresh=0.25)
            v_metrics["p2_workers"] += len(p2_person_dets)
            v_metrics["p2_ppe_dets"] += len(p2_kept_ppe)

            tracked_p2 = p2_tracker.update(p2_person_dets, timestamp=sim_ts)
            for tid, tbox, _, _, _ in tracked_p2:
                # Kiểm tra xem công nhân tid này có bị gán thiếu mũ/áo trong frame hiện tại không
                has_helmet = False
                has_vest = False
                for pbox, pcls, _ in p2_kept_ppe:
                    if _box_iou(pbox, tbox) > 0.01 or (
                        tbox[0] - 20 <= (pbox[0] + pbox[2]) / 2 <= tbox[2] + 20
                        and tbox[1] - 25 <= (pbox[1] + pbox[3]) / 2 <= tbox[3] + 20
                    ):
                        if pcls == "helmet":
                            has_helmet = True
                        elif pcls == "vest":
                            has_vest = True
                is_violating_now = (not has_helmet) or (not has_vest)
                if tid in p2_prev_state and p2_prev_state[tid] != is_violating_now:
                    v_metrics["p2_flickers"] += 1
                p2_prev_state[tid] = is_violating_now

                # Cảnh báo mỗi khi chuyển từ trạng thái an toàn sang vi phạm (do không có Hysteresis & Cooldown 30s)
                was_violating = p2_alerted_state.get(tid, False)
                if is_violating_now and not was_violating:
                    v_metrics["p2_alerts"] += 1
                p2_alerted_state[tid] = is_violating_now

            v_metrics["p2_time_s"] += (time.perf_counter() - t1) + p1_dt

            # --- PIPELINE 3: AI Safety Monitor (Full System của dự án) ---
            t2 = time.perf_counter()
            workers, site_objects, filtered_ppe = assoc_engine.detect_and_associate(
                frame=frame,
                zone_manager=None,
                active_rules=active_rules,
                timestamp=sim_ts,
                camera_id=v_name,
            )
            v_metrics["p3_workers"] += len(workers)
            v_metrics["p3_ppe_dets"] += len(filtered_ppe)

            if workers:
                raw_w_boxes = [(w.bbox, "worker", w.confidence) for w in workers]
                tracked_p3 = p3_tracker.update(raw_w_boxes, timestamp=sim_ts)
                assigned_w_indices: Set[int] = set()
                for tid, tbox, _, _, _ in tracked_p3:
                    # Khớp chính xác 1-1 theo bbox gốc trước, sau đó theo IoU
                    matched_idx: int | None = None
                    for w_idx, w in enumerate(workers):
                        if w_idx not in assigned_w_indices and w.bbox == tbox:
                            matched_idx = w_idx
                            break
                    if matched_idx is None:
                        for w_idx, w in enumerate(workers):
                            if w_idx not in assigned_w_indices and calculate_iou(w.bbox, tbox) > 0.30:
                                matched_idx = w_idx
                                break
                    if matched_idx is not None:
                        workers[matched_idx].track_id = tid
                        assigned_w_indices.add(matched_idx)

                # Đo độ nhấp nháy TRƯỚC khi áp dụng 5-frame Temporal Hysteresis
                for w in workers:
                    raw_viol = len(w.missing_ppe) > 0
                    if w.track_id in p3_raw_prev_state and p3_raw_prev_state[w.track_id] != raw_viol:
                        v_metrics["p3_raw_flickers_no_hysteresis"] += 1
                    p3_raw_prev_state[w.track_id] = raw_viol

                assoc_engine.apply_temporal_smoothing(workers, active_rules, camera_id=v_name)

                # Đo độ nhấp nháy SAU khi áp dụng 5-frame Temporal Hysteresis
                for w in workers:
                    is_violating_p3 = len(w.missing_ppe) > 0
                    if w.track_id in p3_prev_state and p3_prev_state[w.track_id] != is_violating_p3:
                        v_metrics["p3_flickers"] += 1
                    p3_prev_state[w.track_id] = is_violating_p3

                    for m_item in w.missing_ppe:
                        if not p3_tracker.is_alerted(w.track_id, m_item):
                            p3_tracker.mark_alerted(w.track_id, m_item)
                            v_metrics["p3_alerts"] += 1

            # Chạy PoseEngine & SafetyRelationEngine (mỗi 3 frame giống cơ chế cache thực tế trên stream)
            if frame_idx % 3 == 1:
                tracked_boxes = [(w.track_id, w.bbox) for w in workers]
                poses = pose_engine.analyze_frame(frame, tracked_person_bboxes=tracked_boxes)
                for p_res in poses:
                    if p_res.is_fallen or p_res.is_bending_risk:
                        v_metrics["p3_context_hazards"] += 1
                if (len(workers) + len(site_objects)) >= 2:
                    relations = relation_engine.infer_from_entities(frame, workers, site_objects)
                    for rel in relations:
                        if rel.is_hazard:
                            v_metrics["p3_context_hazards"] += 1

            v_metrics["p3_time_s"] += time.perf_counter() - t2

        cap.release()

        n_f = max(1, v_metrics["frames"])
        v_metrics["p1_fps"] = round(n_f / max(1e-6, v_metrics["p1_time_s"]), 1)
        v_metrics["p2_fps"] = round(n_f / max(1e-6, v_metrics["p2_time_s"]), 1)
        v_metrics["p3_fps"] = round(n_f / max(1e-6, v_metrics["p3_time_s"]), 1)
        per_video_results[v_name] = v_metrics

        # Cộng dồn vào totals
        totals["Pipeline1_FrameByFrame"]["frames"] += v_metrics["frames"]
        totals["Pipeline1_FrameByFrame"]["ppe_detections"] += v_metrics["p1_ppe_dets"]
        totals["Pipeline1_FrameByFrame"]["alerts_triggered"] += v_metrics["p1_alerts"]
        totals["Pipeline1_FrameByFrame"]["total_time_s"] += v_metrics["p1_time_s"]

        totals["Pipeline2_OpenSource_PoseTrack"]["frames"] += v_metrics["frames"]
        totals["Pipeline2_OpenSource_PoseTrack"]["worker_detections"] += v_metrics["p2_workers"]
        totals["Pipeline2_OpenSource_PoseTrack"]["ppe_detections"] += v_metrics["p2_ppe_dets"]
        totals["Pipeline2_OpenSource_PoseTrack"]["alerts_triggered"] += v_metrics["p2_alerts"]
        totals["Pipeline2_OpenSource_PoseTrack"]["flicker_events"] += v_metrics["p2_flickers"]
        totals["Pipeline2_OpenSource_PoseTrack"]["total_time_s"] += v_metrics["p2_time_s"]

        totals["Pipeline3_AISafetyMonitor_Ours"]["frames"] += v_metrics["frames"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["worker_detections"] += v_metrics["p3_workers"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["ppe_detections"] += v_metrics["p3_ppe_dets"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["alerts_triggered"] += v_metrics["p3_alerts"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["raw_flicker_events_no_hysteresis"] = (
            totals["Pipeline3_AISafetyMonitor_Ours"].get("raw_flicker_events_no_hysteresis", 0)
            + v_metrics["p3_raw_flickers_no_hysteresis"]
        )
        totals["Pipeline3_AISafetyMonitor_Ours"]["flicker_events"] += v_metrics["p3_flickers"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["context_hazards"] += v_metrics["p3_context_hazards"]
        totals["Pipeline3_AISafetyMonitor_Ours"]["total_time_s"] += v_metrics["p3_time_s"]

    for p_key, p_val in totals.items():
        nf = max(1, p_val["frames"])
        p_val["avg_fps"] = round(nf / max(1e-6, p_val["total_time_s"]), 1)
        p_val["avg_latency_ms"] = round((p_val["total_time_s"] * 1000.0) / nf, 2)
        p_val["total_time_s"] = round(p_val["total_time_s"], 2)

    return {"per_video": per_video_results, "totals": totals}


def print_benchmark_tables(data: Dict[str, Any]) -> None:
    """In bảng tổng hợp kết quả thực nghiệm dễ đọc trực tiếp ra màn hình Terminal.

    Args:
        data: Từ điển kết quả benchmark đầy đủ (1A, 1B, Cách 2).
    """
    sep = "=" * 96
    print(f"\n{sep}")
    print(f" BÁO CÁO KẾT QUẢ THỰC NGHIỆM ĐỐI SÁNH — THIẾT BỊ: {data.get('hardware', 'N/A')}")
    print(sep)

    # 1. Bảng 1A: Detector Benchmark
    m1a = data.get("method_1a_detector_benchmark") or {}
    if m1a:
        print("\n[1A] ĐỐI SÁNH CẤP ĐỘ DETECTOR TRÊN TẬP TEST (517 ẢNH):")
        print(f"  {'Mô hình':<22} | {'Core mAP@50':>11} | {'All mAP@50':>10} | {'Recall (10 lớp)':>15} | {'F1-Score':>9} | {'Tốc độ':>16}")
        print("  " + "-" * 92)
        for name, row in m1a.items():
            print(
                f"  {name:<22} | "
                f"{row.get('core_ppe_mAP50', 0) * 100:>10.2f}% | "
                f"{row.get('overall_mAP50', 0) * 100:>9.2f}% | "
                f"{row.get('overall_recall', 0) * 100:>14.2f}% | "
                f"{row.get('overall_f1', 0) * 100:>8.2f}% | "
                f"{row.get('inference_ms', 0):>5.2f}ms ({row.get('inference_fps', 0):.1f} FPS)"
            )

    # 2. Bảng 1B: 3 Hệ thống trên Tập ảnh Test
    m1b = (data.get("method_1b_testset_system_comparison") or {}).get("methods") or {}
    if m1b:
        num_imgs = data.get("method_1b_testset_system_comparison", {}).get("num_test_images", 517)
        print(f"\n[1B] ĐỐI SÁNH 3 PHƯƠNG ÁN NHẬN THỨC PPE TRÊN TẬP TEST ({num_imgs} ẢNH):")
        print(f"  {'Phương án':<25} | {'Precision':>9} | {'Recall':>8} | {'F1-Score':>9} | {'Accuracy':>9} | {'Báo nhầm':>8} | {'FPS':>8}")
        print("  " + "-" * 90)
        for name, row in m1b.items():
            print(
                f"  {name:<25} | "
                f"{row.get('macro_precision', 0) * 100:>8.2f}% | "
                f"{row.get('macro_recall', 0) * 100:>7.2f}% | "
                f"{row.get('macro_f1', 0) * 100:>8.2f}% | "
                f"{row.get('macro_accuracy', 0) * 100:>8.2f}% | "
                f"{row.get('false_alarm_frames_on_violations', 0):>8d} | "
                f"{row.get('fps', 0):>7.1f}"
            )

    # 3. Bảng Cách 2: 3 Pipeline trên Video CCTV công trường thực tế
    m2 = (data.get("method_2_real_videos_system_comparison") or {}).get("totals") or {}
    if m2:
        p1 = m2.get("Pipeline1_FrameByFrame", {})
        p3 = m2.get("Pipeline3_AISafetyMonitor_Ours", {})
        frames_cnt = p3.get("frames") or p1.get("frames") or 0
        print(f"\n[CÁCH 2] ĐỐI SÁNH 3 PIPELINE TRÊN VIDEO CÔNG TRƯỜNG THỰC TẾ ({frames_cnt} KHUNG HÌNH):")
        print(
            f"  {'Hệ thống Pipeline':<32} | {'Lượt Worker':>11} | {'Lượt PPE':>9} | "
            f"{'Cảnh báo':>9} | {'Nhấp nháy':>9} | {'Ngữ cảnh':>8} | {'FPS TB':>7}"
        )
        print("  " + "-" * 94)
        for name, row in m2.items():
            w_cnt = str(row["worker_detections"]) if "worker_detections" in row else "N/A"
            print(
                f"  {name:<32} | "
                f"{w_cnt:>11} | "
                f"{row.get('ppe_detections', 0):>9d} | "
                f"{row.get('alerts_triggered', 0):>9d} | "
                f"{row.get('flicker_events', 0):>9d} | "
                f"{row.get('context_hazards', 0):>8d} | "
                f"{row.get('avg_fps', 0):>6.1f}"
            )
        p1_alerts = p1.get("alerts_triggered", 0)
        p3_alerts = p3.get("alerts_triggered", 0)
        raw_flk = p3.get("raw_flicker_events_no_hysteresis", 0)
        flk = p3.get("flicker_events", 0)
        if p1_alerts > 0:
            spam_red = (1.0 - p3_alerts / p1_alerts) * 100.0
            print(f"\n  => Giảm bão cảnh báo trùng lặp (P3 so với P1): -{spam_red:.1f}% ({p1_alerts} -> {p3_alerts} cảnh báo)")
        if raw_flk > 0:
            flk_red = (1.0 - flk / raw_flk) * 100.0
            print(f"  => Giảm nhấp nháy nhãn nhờ Hysteresis 5 khung: -{flk_red:.1f}% ({raw_flk} -> {flk} lần)")

    print(f"{sep}\n")


def main() -> None:
    """Chạy benchmark đối sánh (hoặc hiển thị ngay bảng kết quả đã lưu) ra màn hình Terminal."""
    parser = argparse.ArgumentParser(
        description="Thực nghiệm đối sánh mô hình & toàn hệ thống AI Safety Monitor."
    )
    parser.add_argument(
        "--show-saved",
        action="store_true",
        help="Hiển thị ngay bảng kết quả thực nghiệm đã lưu trong reports/benchmark_comparison_results.json (< 0.1s).",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Chạy kiểm chứng nhanh trên tập con (40 ảnh Test + 80 khung hình/video) để demo trực tiếp (~25 giây).",
    )
    parser.add_argument(
        "--only-videos",
        action="store_true",
        help="Chỉ chạy đối sánh Cách 2 trên các video công trường thực tế (dùng trên máy mới không tải ppe_dataset).",
    )
    parser.add_argument(
        "--all-videos",
        action="store_true",
        help="Chạy trên toàn bộ video .mp4 trong data/videos thay vì 5 video đối chuẩn mặc định.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Đường dẫn tệp JSON lưu kết quả (mặc định ghi vào reports/benchmark_comparison_results.json khi chạy full).",
    )
    args = parser.parse_args()

    default_saved_path = PROJECT_ROOT / "reports" / "benchmark_comparison_results.json"
    if args.show_saved:
        if not default_saved_path.exists():
            logger.error("Chưa có tệp kết quả lưu sẵn tại: %s", default_saved_path)
            return
        with open(default_saved_path, "r", encoding="utf-8") as f:
            saved_data = json.load(f)
        print_benchmark_tables(saved_data)
        return

    device = "0" if torch.cuda.is_available() else "cpu"
    gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    logger.info("Thiết bị thực nghiệm: %s (device=%s)", gpu_name, device)

    max_imgs = 40 if args.quick else None
    max_vid_frames = 80 if args.quick else None

    res_1a: Dict[str, Any] = {}
    res_1b: Dict[str, Any] = {}
    if not args.only_videos:
        if not args.quick:
            res_1a = run_detector_level_benchmark(device=device)
        res_1b = run_system_perception_on_testset(device=device, max_images=max_imgs)

    res_2 = run_video_system_benchmark(
        device=device,
        max_frames_per_video=max_vid_frames,
        all_videos=args.all_videos,
    )

    full_output = {
        "hardware": gpu_name,
        "method_1a_detector_benchmark": res_1a,
        "method_1b_testset_system_comparison": res_1b,
        "method_2_real_videos_system_comparison": res_2,
    }

    print_benchmark_tables(full_output)

    if args.output:
        out_path = Path(args.output)
    elif args.quick:
        out_path = PROJECT_ROOT / "reports" / "benchmark_quick_preview.json"
    else:
        out_path = default_saved_path

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(full_output, f, indent=2, ensure_ascii=False)

    logger.info("Đã lưu kết quả thực nghiệm tại: %s", out_path)


if __name__ == "__main__":
    main()

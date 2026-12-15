"""Site Machinery Detection Normalization, Filtering & Semantic Verification Module.

Cung cấp các tiện ích và bộ xác thực ngoại tuyến giúp hợp nhất mô hình chuyên dụng phát hiện
máy móc công trường (`excavator`, `truck`, `loader`, `crane`, ...) với hệ thống nhận thức hiện trường:
1. Chuẩn hóa tên lớp từ các bộ dữ liệu khác nhau về nhãn chuẩn của hệ thống.
2. Lọc nhiễu hình học (cạnh khung hình, hộp quá nhỏ) và loại trừ hộp ôm công nhân đứng cạnh giàn cốt thép.
3. Khử trùng lặp hộp lồng nhau (IoU + IoS) để không vẽ chồng nhiều khung lên cùng một máy xúc.
4. Xác thực ngữ nghĩa ngoại tuyến bằng CLIP (ViT-B/32) kết hợp cache theo dấu vết để loại bỏ
   nhận nhầm hòm vật tư, bạt che, tường bê tông, nhà dân hoặc biển quảng cáo.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import cv2
import numpy as np
import torch
from PIL import Image

logger = logging.getLogger("MachineryVerifier")

BBox = Tuple[int, int, int, int]
DetectionItem = Tuple[BBox, str, float]

# Bảng ánh xạ nhãn thô từ nhiều mô hình sang nhãn thực thể máy móc chuẩn
MACHINERY_LABEL_ALIAS_MAP: Dict[str, str] = {
    "excavator": "excavator",
    "excavators": "excavator",
    "hydraulic excavator": "excavator",
    "crawler excavator": "excavator",
    "backhoe": "backhoe",
    "dump_truck": "truck",
    "dump truck": "truck",
    "tipper": "truck",
    "truck": "truck",
    "wheel_loader": "loader",
    "wheel loader": "loader",
    "loader": "loader",
    "bulldozer": "bulldozer",
    "dozer": "bulldozer",
    "crane": "crane",
    "tower crane": "crane",
    "tower_crane": "crane",
    "mobile_crane": "crane",
    "concrete_mixer": "concrete_mixer",
    "concrete mixer": "concrete_mixer",
    "mixer_truck": "concrete_mixer",
    "concrete_pump": "concrete_pump",
    "concrete pump": "concrete_pump",
    "concrete pump truck": "concrete_pump",
    "forklift": "forklift",
    "roller": "roller",
    "compactor": "roller",
    "car": "vehicle",
    "vehicle": "vehicle",
    "bus": "transit_vehicle",
    "transit_vehicle": "transit_vehicle",
}

# Bảng nhãn hiển thị tiếng Việt không dấu chuẩn trên HUD OpenCV
MACHINERY_HUD_LABELS: Dict[str, str] = {
    "excavator": "MAY XUC",
    "backhoe": "MAY DAO",
    "truck": "XE TAI",
    "loader": "XE XUC LAT",
    "crane": "CAU THAP",
    "concrete_pump": "BOM BE TONG",
    "concrete_mixer": "XE BON",
    "bulldozer": "XE UI",
    "forklift": "XE NANG",
    "roller": "XE LU",
    "vehicle": "XE CO GIOI",
    "transit_vehicle": "XE CHO NGUOI",
}

# Các loại máy móc hạng nặng có bán kính nguy hiểm điểm mù mở rộng (120px)
HEAVY_MACHINERY_LABELS: Set[str] = {
    "excavator",
    "backhoe",
    "truck",
    "loader",
    "bulldozer",
    "crane",
    "concrete_mixer",
    "concrete_pump",
    "forklift",
    "roller",
}

# Prompt phân tách máy móc thi công thật với nhiễu nền thường gặp trên công trường
DEFAULT_MACHINERY_POS_PROMPTS: Tuple[str, ...] = (
    "a heavy yellow or tracked construction excavator digging machine",
    "a dump truck, tipper truck, or concrete mixer truck",
    "a wheel loader, bulldozer, forklift, or mobile crane on a job site",
)

DEFAULT_MACHINERY_NEG_PROMPTS: Tuple[str, ...] = (
    "a hand wheelbarrow or sand pile pushed by a person",
    "a residential house, apartment building, or multi-story building",
    "a roadside shop kiosk, tin roof shed, red store awning, or street billboard",
    "a street signboard, commercial banner, or red advertisement sign",
    "a wooden crate, tool box, metal bin, or bundle of construction materials",
    "a concrete wall, steel rebar cage, or construction workers standing",
)


def normalize_machinery_label(raw_label: str) -> Optional[str]:
    """Chuẩn hóa tên lớp thô về nhãn máy móc công trường hợp lệ.

    Args:
        raw_label: Tên lớp trả về từ mô hình YOLO (vd: 'excavators', 'dump_truck').

    Returns:
        Optional[str]: Nhãn chuẩn (vd: 'excavator', 'truck') hoặc None nếu không thuộc nhóm xe/máy móc.
    """
    if not raw_label:
        return None
    key = raw_label.strip().lower()
    return MACHINERY_LABEL_ALIAS_MAP.get(key)


def get_machinery_hud_label(label: str) -> str:
    """Tra cứu nhãn hiển thị ngắn gọn trên HUD cho một loại máy móc công trường.

    Args:
        label: Nhãn máy móc chuẩn hoặc chứa từ khóa chuẩn.

    Returns:
        str: Chuỗi nhãn HUD không dấu (vd: 'MAY XUC', 'XE TAI').
    """
    lbl = (label or "").strip().lower()
    if lbl in MACHINERY_HUD_LABELS:
        return MACHINERY_HUD_LABELS[lbl]
    for key, hud_text in MACHINERY_HUD_LABELS.items():
        if key in lbl:
            return hud_text
    return lbl.upper() or "MAY MOC"


def compute_worker_cover_ratio(candidate_box: BBox, worker_boxes: Sequence[BBox]) -> float:
    """Tính tỷ lệ diện tích hộp ứng viên bị che phủ bởi các bounding box công nhân.

    Giúp loại bỏ lỗi mô hình máy móc gán nhãn nhầm cụm công nhân đứng sát lồng thép thành máy xúc.

    Args:
        candidate_box: Hộp ứng viên (x1, y1, x2, y2).
        worker_boxes: Danh sách hộp công nhân [(x1, y1, x2, y2), ...].

    Returns:
        float: Tỷ lệ giao cắt trên diện tích hộp ứng viên trong đoạn [0.0, 1.0].
    """
    if not worker_boxes:
        return 0.0
    x1, y1, x2, y2 = candidate_box
    area = max(1, max(0, x2 - x1) * max(0, y2 - y1))
    total_inter = 0
    for wx1, wy1, wx2, wy2 in worker_boxes:
        ix1 = max(x1, wx1)
        iy1 = max(y1, wy1)
        ix2 = min(x2, wx2)
        iy2 = min(y2, wy2)
        if ix2 > ix1 and iy2 > iy1:
            total_inter += (ix2 - ix1) * (iy2 - iy1)
    return min(1.0, float(total_inter) / float(area))


def box_ios(box1: BBox, box2: BBox) -> float:
    """Tính tỷ lệ giao cắt trên diện tích hộp nhỏ hơn (Intersection-over-Smaller)."""
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter <= 0:
        return 0.0
    a1 = max(1, (box1[2] - box1[0]) * (box1[3] - box1[1]))
    a2 = max(1, (box2[2] - box2[0]) * (box2[3] - box2[1]))
    return float(inter) / float(min(a1, a2))


def deduplicate_machinery_detections(
    detections: Sequence[DetectionItem],
    iou_threshold: float = 0.45,
    ios_threshold: float = 0.65,
) -> List[DetectionItem]:
    """Khử trùng lặp và gộp các hộp con lồng bên trong cùng một thực thể máy móc.

    Ngoài IoU chuẩn, hàm còn ưu tiên giữ hộp bao toàn thân máy xúc (khi chênh lệch độ tin cậy
    <= 0.25) thay vì giữ mỗi hộp mảnh ôm phần cần gầu bên trong nó.

    Args:
        detections: Danh sách [(bbox, label, confidence)].
        iou_threshold: Ngưỡng IoU tối thiểu để coi là trùng lặp.
        ios_threshold: Ngưỡng Intersection-over-Smaller tối thiểu để coi là lồng nhau.

    Returns:
        List[DetectionItem]: Danh sách hộp đã khử trùng lặp.
    """
    if not detections:
        return []

    det_list = list(detections)
    suppressed_inner: Set[int] = set()
    areas = [max(1, (d[0][2] - d[0][0]) * (d[0][3] - d[0][1])) for d in det_list]

    # Bước 1: Loại bỏ các hộp con (như cần gầu) nằm gọn trong hộp toàn thân lớn hơn đáng kể
    for idx_i, (box_i, cls_i, conf_i) in enumerate(det_list):
        for idx_j, (box_j, cls_j, conf_j) in enumerate(det_list):
            if idx_i == idx_j or cls_i != cls_j:
                continue
            if areas[idx_j] >= areas[idx_i] * 1.35 and conf_j >= 0.20 and conf_j >= (conf_i - 0.25):
                if box_ios(box_i, box_j) >= ios_threshold:
                    suppressed_inner.add(idx_i)
                    break

    remaining = [d for idx, d in enumerate(det_list) if idx not in suppressed_inner]

    # Bước 2: Khử trùng lặp NMS chuẩn theo độ tin cậy và diện tích
    sorted_dets = sorted(
        remaining,
        key=lambda item: (
            round(item[2], 1),
            max(1, (item[0][2] - item[0][0]) * (item[0][3] - item[0][1])),
            item[2],
        ),
        reverse=True,
    )
    kept: List[DetectionItem] = []

    for box, cls_name, conf in sorted_dets:
        bx1, by1, bx2, by2 = box
        b_area = max(1, (bx2 - bx1) * (by2 - by1))
        is_dup = False

        for k_box, k_cls, _ in kept:
            if k_cls != cls_name:
                continue
            kx1, ky1, kx2, ky2 = k_box
            ix1, iy1 = max(bx1, kx1), max(by1, ky1)
            ix2, iy2 = min(bx2, kx2), min(by2, ky2)
            inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            if inter <= 0:
                continue

            k_area = max(1, (kx2 - kx1) * (ky2 - ky1))
            union = b_area + k_area - inter
            iou = float(inter) / float(max(1, union))
            ios = float(inter) / float(min(b_area, k_area))
            if iou >= iou_threshold or ios >= ios_threshold:
                is_dup = True
                break

        if not is_dup:
            kept.append((box, cls_name, conf))

    return kept


class SiteMachineryVerifier:
    """Bộ lọc hình học và xác thực ngữ nghĩa CLIP ngoại tuyến cho phát hiện máy móc công trường."""

    def __init__(
        self,
        enable_clip: bool = True,
        clip_threshold: float = 0.62,
        fallback_min_conf: float = 0.48,
        worker_overlap_max: float = 0.40,
        min_long_side_ratio: float = 0.12,
        min_short_side_ratio: float = 0.11,
        min_area_px: int = 3500,
        device: Optional[str] = None,
        clip_cache_dir: Optional[str] = None,
    ) -> None:
        """Khởi tạo SiteMachineryVerifier.

        Args:
            enable_clip: Bật/tắt xác thực ngữ nghĩa CLIP (chỉ nạp khi có sẵn cache ngoại tuyến).
            clip_threshold: Ngưỡng xác suất tối thiểu để CLIP xác nhận là máy móc thi công.
            fallback_min_conf: Ngưỡng confidence tối thiểu khi không dùng CLIP.
            worker_overlap_max: Tỷ lệ diện tích hộp bị công nhân che phủ tối đa trước khi loại.
            min_long_side_ratio: Tỷ lệ cạnh dài tối thiểu so với cạnh ngắn khung hình.
            min_short_side_ratio: Tỷ lệ cạnh ngắn tối thiểu so với cạnh ngắn khung hình.
            min_area_px: Diện tích hộp tối thiểu (pixel^2).
            device: Thiết bị suy luận CLIP ('cuda', 'cpu', '0' hoặc None để tự động).
            clip_cache_dir: Thư mục chứa file `ViT-B-32.pt` (mặc định `~/.cache/clip`).
        """
        self.enable_clip = enable_clip
        self.clip_threshold = clip_threshold
        self.fallback_min_conf = fallback_min_conf
        self.worker_overlap_max = worker_overlap_max
        self.min_long_side_ratio = min_long_side_ratio
        self.min_short_side_ratio = min_short_side_ratio
        self.min_area_px = min_area_px

        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        elif str(device).isdigit():
            self.device = f"cuda:{device}" if torch.cuda.is_available() else "cpu"
        else:
            self.device = "cuda" if ("cuda" in str(device).lower() and torch.cuda.is_available()) else "cpu"

        self.clip_cache_dir = clip_cache_dir or os.getenv(
            "CLIP_CACHE_DIR",
            os.path.join(os.path.expanduser("~"), ".cache", "clip"),
        )
        self.clip_model: Optional[Any] = None
        self.clip_preprocess: Optional[Any] = None
        self.text_features: Optional[torch.Tensor] = None
        self.pos_prompt_count: int = len(DEFAULT_MACHINERY_POS_PROMPTS)
        self._clip_load_attempted: bool = False

    @property
    def is_clip_active(self) -> bool:
        """Kiểm tra bộ xác thực CLIP ngoại tuyến đã sẵn sàng hay chưa."""
        if self.enable_clip and not self._clip_load_attempted:
            self._load_clip_offline()
        return self.clip_model is not None and self.text_features is not None

    def _load_clip_offline(self) -> None:
        """Nạp mô hình CLIP ViT-B/32 từ cache nội bộ (tuyệt đối không tự tải qua mạng)."""
        self._clip_load_attempted = True
        if not self.enable_clip:
            return

        weights_file = os.path.join(self.clip_cache_dir, "ViT-B-32.pt")
        if not os.path.exists(weights_file):
            logger.info(
                "Không tìm thấy cache CLIP ngoại tuyến tại %s; chuyển sang chế độ lọc hình học.",
                weights_file,
            )
            return

        try:
            import clip  # type: ignore

            model, preprocess = clip.load(
                "ViT-B/32",
                device=self.device,
                download_root=self.clip_cache_dir,
            )
            model.eval()
            prompts = list(DEFAULT_MACHINERY_POS_PROMPTS) + list(DEFAULT_MACHINERY_NEG_PROMPTS)
            tokens = clip.tokenize(prompts).to(self.device)
            with torch.no_grad():
                text_feat = model.encode_text(tokens)
                text_feat = text_feat / text_feat.norm(dim=-1, keepdim=True)

            self.clip_model = model
            self.clip_preprocess = preprocess
            self.text_features = text_feat
            logger.info(
                "Đã kích hoạt SiteMachineryVerifier với CLIP ViT-B/32 ngoại tuyến trên %s.",
                self.device,
            )
        except Exception as exc:
            logger.warning("Không thể khởi tạo CLIP verifier (%s). Dùng bộ lọc hình học.", exc)
            self.clip_model = None
            self.clip_preprocess = None
            self.text_features = None

    def filter_geometric_candidates(
        self,
        candidates: Sequence[DetectionItem],
        worker_boxes: Sequence[BBox],
        frame_shape: Tuple[int, ...],
    ) -> List[DetectionItem]:
        """Lọc ứng viên máy móc theo kích thước, mảnh cắt mép khung hình và độ chồng lên người.

        Args:
            candidates: Danh sách ứng viên thô [(bbox, raw_or_canonical_label, conf)].
            worker_boxes: Danh sách bounding box công nhân hiện tại.
            frame_shape: Kích thước khung hình `(H, W, ...)`.

        Returns:
            List[DetectionItem]: Danh sách ứng viên hợp lệ đã chuẩn hóa nhãn và khử trùng lặp.
        """
        if not candidates:
            return []

        h_frame, w_frame = int(frame_shape[0]), int(frame_shape[1])
        min_dim = max(1, min(w_frame, h_frame))
        min_long_px = min_dim * self.min_long_side_ratio
        min_short_px = min_dim * self.min_short_side_ratio

        filtered: List[DetectionItem] = []
        for box, raw_label, conf in candidates:
            canonical = normalize_machinery_label(raw_label)
            if canonical is None:
                continue

            x1, y1, x2, y2 = box
            x1 = max(0, min(w_frame - 1, int(x1)))
            y1 = max(0, min(h_frame - 1, int(y1)))
            x2 = max(0, min(w_frame, int(x2)))
            y2 = max(0, min(h_frame, int(y2)))
            bw = x2 - x1
            bh = y2 - y1
            if bw <= 0 or bh <= 0:
                continue

            if max(bw, bh) < min_long_px or min(bw, bh) < min_short_px or (bw * bh) < self.min_area_px:
                continue

            # Mảnh cắt hẹp ở sát mép khung hình với độ tin cậy chưa đủ cao thường là nhiễu
            is_edge_sliver = (x1 <= 4 or x2 >= w_frame - 4) and bw < 90 and conf < 0.50
            if is_edge_sliver:
                continue

            # Loại bỏ hộp nhỏ bị công nhân chiếm phần lớn diện tích (tránh nhận nhầm người là máy xúc)
            cover_ratio = compute_worker_cover_ratio((x1, y1, x2, y2), worker_boxes)
            if cover_ratio >= self.worker_overlap_max and bw < w_frame * 0.35:
                continue

            filtered.append(((x1, y1, x2, y2), canonical, float(conf)))

        return deduplicate_machinery_detections(filtered)

    def _lookup_cached_clip_score(
        self,
        box: BBox,
        label: str,
        cache_entries: Optional[List[Dict[str, Any]]],
        now: float,
        ttl_seconds: float = 2.0,
    ) -> Optional[float]:
        """Tìm điểm xác thực CLIP còn hiệu lực cho vùng hộp tương ứng trong bộ nhớ đệm."""
        if not cache_entries:
            return None
        bx1, by1, bx2, by2 = box
        b_area = max(1, (bx2 - bx1) * (by2 - by1))
        for entry in cache_entries:
            if entry.get("label") != label:
                continue
            if (now - float(entry.get("ts", 0.0))) > ttl_seconds:
                continue
            ex1, ey1, ex2, ey2 = entry["bbox"]
            ix1, iy1 = max(bx1, ex1), max(by1, ey1)
            ix2, iy2 = min(bx2, ex2), min(by2, ey2)
            inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            if inter <= 0:
                continue
            e_area = max(1, (ex2 - ex1) * (ey2 - ey1))
            iou = float(inter) / float(max(1, b_area + e_area - inter))
            if iou >= 0.60:
                return float(entry["score"])
        return None

    def verify_proposals(
        self,
        frame: Optional[np.ndarray],
        candidates: Sequence[DetectionItem],
        worker_boxes: Sequence[BBox],
        cache_entries: Optional[List[Dict[str, Any]]] = None,
        now: Optional[float] = None,
    ) -> List[DetectionItem]:
        """Xác thực toàn diện các ứng viên máy móc bằng hình học và CLIP ngoại tuyến.

        Args:
            frame: Khung hình BGR gốc. Nếu None, chỉ lọc hình học + ngưỡng fallback.
            candidates: Danh sách ứng viên [(bbox, raw_label, conf)].
            worker_boxes: Danh sách bbox công nhân.
            cache_entries: Danh sách cache CLIP theo camera (sẽ được cập nhật in-place nếu truyền).
            now: Thời điểm hiện tại (epoch seconds).

        Returns:
            List[DetectionItem]: Danh sách phát hiện máy móc đã được kiểm chứng.
        """
        if not candidates:
            return []

        shape = frame.shape if frame is not None else (540, 960, 3)
        geom_cands = self.filter_geometric_candidates(candidates, worker_boxes, shape)
        if not geom_cands:
            return []

        ts = time.time() if now is None else float(now)
        if cache_entries is not None:
            cache_entries[:] = [e for e in cache_entries if (ts - float(e.get("ts", 0.0))) <= 2.5]

        # Nếu thiếu frame hoặc CLIP không khả dụng, áp dụng ngưỡng tin cậy cao hơn để tránh nhiễu
        if frame is None or not self.is_clip_active:
            return [item for item in geom_cands if item[2] >= self.fallback_min_conf]

        verified: List[DetectionItem] = []
        uncached_items: List[DetectionItem] = []
        uncached_tensors: List[torch.Tensor] = []

        for box, lbl, conf in geom_cands:
            cached_score = self._lookup_cached_clip_score(box, lbl, cache_entries, ts)
            if cached_score is not None:
                if cached_score >= self.clip_threshold:
                    verified.append((box, lbl, conf))
                continue

            x1, y1, x2, y2 = box
            crop = frame[y1:y2, x1:x2]
            if crop.size == 0:
                continue
            pil_img = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            uncached_tensors.append(self.clip_preprocess(pil_img))
            uncached_items.append((box, lbl, conf))

        if uncached_tensors:
            try:
                batch = torch.stack(uncached_tensors).to(self.device)
                with torch.no_grad():
                    img_feat = self.clip_model.encode_image(batch)
                    img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)
                    probs = (100.0 * img_feat @ self.text_features.T).softmax(dim=-1).cpu().tolist()

                for (box, lbl, conf), pvec in zip(uncached_items, probs):
                    mach_prob = float(sum(pvec[: self.pos_prompt_count]))
                    if cache_entries is not None:
                        cache_entries.append({"bbox": box, "label": lbl, "score": mach_prob, "ts": ts})
                    if mach_prob >= self.clip_threshold:
                        verified.append((box, lbl, conf))
            except Exception as exc:
                logger.warning("Lỗi suy luận CLIP xác thực máy móc (%s). Áp dụng ngưỡng fallback.", exc)
                for box, lbl, conf in uncached_items:
                    if conf >= self.fallback_min_conf:
                        verified.append((box, lbl, conf))

        return deduplicate_machinery_detections(verified)

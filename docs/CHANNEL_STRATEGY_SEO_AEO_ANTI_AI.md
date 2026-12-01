# ZooBeat Studio — Chiến Lược Tăng Trưởng, SEO/AEO, Anti-AI & Vận Hành 4 Shorts + 1 Long/Ngày

## 1. Kiến Trúc Chống Gắn Nhãn AI & Tuân Thủ COPPA Tuyệt Đối
- **Nhãn Đối Tượng (COPPA):** Kênh định vị **General Audience / Family-Friendly** (`selfDeclaredMadeForKids: false`). Không sử dụng từ khóa mầm non (`kids`, `baby`, `toddler`, `nursery rhymes`) ở tiêu đề/mô tả/tag/script; bộ lọc `scripts/qc_gate.py` tự động chặn trước khi đăng nếu lọt từ cấm.
- **Chống Gắn Nhãn AI (`containsSyntheticMedia: false`):**
  1. **100% ảnh chụp động vật THẬT** (CC0/CC-BY từ `iNaturalist Research-Grade`, `Openverse Commercial`, `Wikimedia Commons`) — không tạo cảnh động vật tả thực bằng AI.
  2. **100% âm thanh động vật THẬT** (từ `Openverse Commercial Audio / Freesound` & `iNaturalist Field Recordings`).
  3. **100% nhạc nền Beat gốc tự phối bằng code** (5 style nhịp điệu `Marimba`, `Kalimba`, `Tropical Bounce`, `Arcade Groove`, `Festival Pop`, micro-humanized velocity/swing + ducking tự động) → 0% bản quyền Content ID.
  4. **Chống AI-Slop:** Xoay vòng 5 giao diện bảng màu + 4 định dạng cấu trúc hoàn toàn khác nhau trong ngày, có nhân vật Mascot 3D Gấu Trúc Đỏ DJ nhất quán, xóa sạch AI clichés, thêm analog room tone `-54 dB`, và xóa metadata khi xuất FFmpeg (`-map_metadata -1`).

## 2. Chuẩn Hóa SEO + AEO (Answer Engine Optimization)
Mỗi video Short & Long đều tự động xuất đủ 5 lớp dữ liệu giúp lên Top YouTube Search, Google Search và Google AI Overviews / YouTube Ask AI:
1. **Direct Answer Lead (Dòng 1–2 mô tả):** Trả lời trực tiếp câu hỏi thật về âm thanh/đặc điểm động vật.
2. **Structured Entity & Key Facts:** Tên thường, tên khoa học, âm thanh đặc trưng, môi trường sống, tốc độ tối đa và sự thật thú vị.
3. **YouTube Chapters (`00:00 ...`)** cho toàn bộ video Long 16:9 để ăn Google Key Moments.
4. **Quick Wildlife FAQ Block:** 3 câu hỏi – đáp ngắn chuẩn giọng tìm kiếm bằng giọng nói (Voice/AI Search).
5. **Phụ đề tiếng Anh chuẩn `.srt` (`captions_en.srt`)** tự động upload cho Long-form để hệ thống tìm kiếm index 100% kịch bản.

## 3. Lộ Trình Tăng Tốc 30 Ngày (Chống Bóp View Kênh Mới)
Điều khiển qua Repository Variable `ZOOBEAT_WARMUP_STAGE` trên GitHub `lehunghup6-lang/zoobeat-studio-youtube`:
- **Ngày 1–7 (`warmup1`):** 2 Shorts/ngày (Slot 1 & 3) + 1 Long mỗi 2 ngày.
- **Ngày 8–14 (`warmup2`):** 3 Shorts/ngày (Slot 1, 2, 4) + 1 Long/ngày.
- **Ngày 15+ (`full`):** Full **4 Shorts + 1 Long/ngày** (`8.300–8.700 / 10.000` units/ngày trên 1 GCP Project miễn phí).

## 4. Phễu Kéo View Shorts → Long (Tăng Tốc 4.000 Giờ BKT)
- 4 Shorts mỗi ngày đều tự động chèn link dẫn về tập Long mới nhất trong phần mô tả và bình luận ghim.
- Mỗi tuần chủ kênh nên vào YouTube Studio gắn **Video liên quan (Related Video)** trên các Short đạt >1.000 view trỏ thẳng vào tập Long *Mega Animal Sound Challenge* mới nhất!

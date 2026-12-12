# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV (hoặc tên nhóm): Hoàng Thị Thanh Nga, 2A202604079
- Lớp (L3A / L3B): L3B
- Domain đã chọn: thuyết minh viên giọng nói cho khách tham quan Văn Miếu – Quốc Tử Giám (nguồn: vanmieu.gov.vn)

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: https://drive.google.com/file/d/1GmCcezQOCi6Jo38gbueaCSADm_9nWmbe/view?usp=sharing

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| Claude Code (Claude Opus 5.5) | Tìm và viết lại nội dung `knowledge/faq.md` từ website di tích; soạn `eval/questions.json`; code và test đo latency (`latency.py`, lệnh `voice-agent latency`); sửa quy tắc 3 trong system prompt; viết script đo `scripts/voice_bench.py`, chạy đo và soạn `ARCHITECTURE.md`, `docs/EVALUATION.md` từ số đo thật |
| OpenAI `gpt-4o-mini-tts` | Đọc câu hỏi thành tiếng khi đo tuning và đánh giá |

Không dùng AI thì ghi "Không sử dụng".

# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Mô tả luồng từ âm thanh người dùng đến âm thanh trả lời, gồm transport, VAD, STT, LLM, tool,
TTS và nơi ghi transcript. Sửa sơ đồ nếu bạn thay đổi pipeline.

```text
Mic ─► WebRTC ─► VAD ─► STT ─► LLM ◄──► search_knowledge
                                │              (knowledge/faq.md)
Loa ◄── WebRTC ◄──────── TTS ◄──┘
```

Transcript (text từng lượt) và latency từng lượt được ghi vào `logs/transcript-<session>.jsonl`.

- **Domain:** thuyết minh viên giọng nói của di tích Văn Miếu – Quốc Tử Giám, Hà Nội.
- **Người dùng:** khách đang chuẩn bị đến hoặc đang đi trong di tích, tiện hỏi bằng giọng nói hơn là
  đọc website.
- **Trong phạm vi:** giờ mở cửa, giá vé, đường đi, gửi xe, nội quy, tiện ích, tour đêm, lịch sử và
  các công trình chính.
- **Ngoài phạm vi:** điểm tham quan khác, ăn uống, khách sạn, thời tiết, tin tức. Agent từ chối.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | OpenAI `gpt-4o-transcribe` | `AGENT_LANGUAGE=vi` | Dùng chung một key; nghe đúng phần lớn câu dài, kém với đoạn dưới khoảng 1 giây (mục 4) |
| LLM | OpenAI `gpt-4.1-mini` | `temperature=0.3`, `max_tokens=300` | Đúng ngang `gpt-4.1` trong thí nghiệm #3, TTFB thấp hơn |
| TTS | OpenAI `gpt-realtime-2.1-mini` | `voice=marin`, `speed=1.0` | Giữ mặc định, chưa so sánh giọng khác |
| VAD / turn-taking | Silero VAD + smart-turn của Pipecat | `stop_secs=0.6`, `confidence=0.7`, cho ngắt lời | Ít cắt câu hơn 0.2, nhanh hơn 1.0 (mục 4) |
| Knowledge base | 28 mục, viết lại từ vanmieu.gov.vn (truy cập 12/12/2026) | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Tìm kiếm từ khoá, không tốn thêm lần gọi API; 88% trên 24 câu eval |

## 3. Grounding và an toàn

- System prompt (`prompts.py`) bắt buộc gọi `search_knowledge` trước mọi câu hỏi kiến thức và chỉ dùng
  thông tin tool trả về. Chào hỏi, cảm ơn, tạm biệt thì không cần gọi tool.
- `found=false`: agent nói chưa có thông tin trong tài liệu rồi gợi ý chủ đề khác. Kết quả tool lúc đó
  là danh sách rỗng.
- Tìm kiếm từ khoá có thể trả về mục không liên quan: hỏi giá vé lăng Bác ra giá vé Văn Miếu với điểm
  0.32. Nâng `KB_MIN_SCORE` lên trên 0.32 sẽ chặn cả các câu đúng có điểm thấp (câu xin chữ được 0.22),
  nên prompt thêm quy tắc: không mục nào nói đúng điều được hỏi thì coi như `found=false`.
- Prompt yêu cầu gọi tool lại cho từng câu hỏi mới, vì khi đo bot từng từ chối mà không tra tài liệu.
- Mô tả tham số `query` yêu cầu LLM không thêm tên di tích vào từ khoá, vì tên này có ở hầu hết các mục và đẩy mục
  đúng ra khỏi top 3. Sau khi sửa, số câu đúng trong phạm vi tăng từ 14/19 lên 18/19 (`docs/EVALUATION.md` mục 4).
- Giới hạn đã biết: trong hội thoại dài, LLM đôi khi vẫn trả lời hoặc từ chối mà không gọi tool.
- Giá vé và giờ mở cửa chỉ lấy từ website chính thức, vì các trang du lịch khác ghi giá mâu thuẫn nhau.
- Transcript ghi text và số đo latency, không ghi âm thanh hay API key. `logs/` và `.env` nằm trong
  `.gitignore`.

## 4. Thí nghiệm tuning

Latency = từ lúc người dùng ngừng nói đến lúc bot bắt đầu phát tiếng. `LatencyObserver`
(`latency.py`) đo tự động từng lượt: lấy thời điểm VAD báo ngừng nói trừ đi `stop_secs`, nên thời gian
chờ im lặng được tính vào kết quả. Số đo ở phía server, chưa gồm độ trễ phát trên trình duyệt. Tổng hợp
bằng `voice-agent latency logs/transcript-<session>.jsonl`. Mỗi cấu hình hỏi cùng ≥ 5 câu.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD_STOP_SECS=0.2`, `gpt-4.1-mini`) | 4.29 | 1 | 5/6 | Câu hỏi tour đêm bị tách, STT nghe thành "Tua bôi tối. Bawa o hom now", bot phải hỏi lại |
| 1 | `VAD_STOP_SECS=0.6` | 5.01 | 1 | 5/5 (*) | Câu tour đêm được nghe trọn và trả lời đúng; "Cho mình hỏi là" vẫn bị tách |
| 2 | `VAD_STOP_SECS=1.0` | 5.77 | 0 | 6/6 | STT nghe đúng cả 6 câu, nhưng chậm nhất |
| 3 | #1 + `LLM_MODEL=gpt-4.1` | 4.81 (*) | 0 | 5/5 (*) | Câu trả lời dài hơn, TTFB của LLM 1.78 s so với 1.24 s ở #1 |

(*) Lần chạy #1 và #3 bị dừng ở câu thứ 6 do hết thời gian đặt cho script. Câu trả lời thứ 6 không được
ghi nên không tính đúng/sai; #3 chỉ có số đo latency của 5 câu. Tính trên cùng 5 câu đầu, #1 là 5.12 s.

TTFB trung bình (giây; LLM là tổng hai lần gọi: chọn tool rồi trả lời):

| # | STT | LLM | TTS |
| --- | ---: | ---: | ---: |
| 0 | 1.19 | 1.20 | 0.57 |
| 1 | 1.72 | 1.24 | 0.70 |
| 2 | 2.30 | 1.38 | 0.70 |
| 3 | 1.77 | 1.78 | 0.31 |

**Cách đo:** `scripts/voice_bench.py` mở kết nối WebRTC như trình duyệt và phát 6 câu hỏi bằng giọng tổng
hợp (OpenAI `gpt-4o-mini-tts`). Cả bốn cấu hình nghe cùng một file âm thanh. Hai câu có quãng ngập ngừng
0.8 giây ở giữa. "Số lần bị cắt lời" là số câu bị tách thành nhiều lượt người dùng.

**Kết luận:** chốt #1, `VAD_STOP_SECS=0.6` với `gpt-4.1-mini`. So với baseline, nó chậm hơn khoảng 0.7 giây
nhưng sửa được câu bị nghe sai. #2 an toàn nhất với người nói ngập ngừng nhưng chậm thêm khoảng 0.8 giây.
`gpt-4.1` không trả lời đúng hơn trong bộ câu này.

**Giới hạn:** mỗi cấu hình chỉ chạy một lần với 6 câu, nên chênh lệch vài phần mười giây có thể do mạng.
Một lần chạy thử baseline trước đó (không đưa
vào bảng vì script còn lỗi chờ) có một lượt mất 17.75 giây: riêng một đoạn "Cho mình hỏi là" STT xử lý
17.7 giây. Độ trễ của API có thể tăng đột biến như vậy ở bất kỳ cấu hình nào. Giọng tổng hợp đọc rõ và không có tiếng ồn, nên chưa đại diện cho người nói thật.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Có, xem câu 20–24 trong `docs/EVALUATION.md` |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Có: STT ra "Tua bôi tối. Bawa o hom now", bot hỏi "Bạn vui lòng nói rõ hơn câu hỏi" |
| Người dùng ngắt lời | Bot dừng nói và trả lời câu mới | Có: chen "Văn Miếu mở cửa mấy giờ?" khi bot đang nói, bot dừng và trả lời đúng câu mới; người thật cũng thử trong video |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo lỗi trước khi chạy | 401: có, key sai báo "key bị từ chối (HTTP 401)". Mất mạng thật trong lúc đo: STT và LLM báo lỗi, TTS bỏ cuộc sau 3 lần nối lại, phải khởi động phiên mới. 429: chưa thử |
| Người dùng im lặng lâu | Bot chờ, không tự nói | Chưa thử riêng; code không có xử lý im lặng |

## 6. Reproducibility

- Python 3.12.10, `pipecat-ai` 1.18.0, Windows 11. Agent và client đo chạy trên cùng một laptop,
  gọi API OpenAI qua Internet. Đo tối 12/12/2026.
- Cấu hình chốt nằm trong `.env.example`; chỉ cần điền `OPENAI_API_KEY`.
- Chạy agent: `voice-agent run`
- Chạy lại thí nghiệm #2: `python scripts/voice_bench.py --set tuning --out logs/t2.json VAD_STOP_SECS=1.0`
- Xem kết quả: `python scripts/bench_report.py logs/t2.json`

# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

```text
Retrieval accuracy: 88% (21/24)
```

Ba câu sai, giữ nguyên để thấy giới hạn của tìm kiếm từ khoá:

| Câu hỏi                                        | Kết quả                       | Nguyên nhân                                                |
| ---------------------------------------------- | ----------------------------- | ---------------------------------------------------------- |
| ông bà mình lớn tuổi rồi có được giảm vé không | không tìm thấy                | "lớn tuổi" không trùng từ với "cao tuổi", "người già"      |
| mặc quần short áo hai dây vào có sao không     | không tìm thấy                | KB chỉ ghi "trang phục lịch sự", không có tên loại quần áo |
| vé vào lăng bác bao nhiêu tiền                 | trả về giá vé Văn Miếu (0.32) | trùng "vé vào", "tiền" dù hỏi địa điểm khác                |

Eval này tìm bằng nguyên văn câu hỏi. Khi chạy thật, LLM viết lại câu thành từ khoá trước khi gọi
tool, nên kết quả bằng giọng nói ở mục 2 có thể khác. Với câu thứ ba, quy tắc 3 của system prompt
yêu cầu LLM coi mục không liên quan là `found=false`.

## 2. Kết quả bằng giọng nói

| #   | Câu hỏi (nói)                                       | STT nghe được                                        | Bot trả lời (tóm tắt)                                             | Đúng tài liệu? | Ghi chú                                                                                                                |
| --- | --------------------------------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------------- |
| 1   | văn miếu mở cửa đến mấy giờ thì đóng                | Văn miếu mở cửa đến mấy giờ thì đóng?                | 8 giờ sáng đến 5 giờ chiều, mọi ngày                              | Đúng           |                                                                                                                        |
| 2   | người lớn vào cửa hết bao nhiêu tiền                | Người lớn vào cửa hết bao nhiêu tiền?                | 70 nghìn đồng                                                     | Đúng           |                                                                                                                        |
| 3   | em là sinh viên thì có được giảm không ạ            | Em là sinh viên thì có được giảm không ạ?            | 35 nghìn đồng, mang thẻ sinh viên                                 | Đúng           |                                                                                                                        |
| 4   | ông bà mình lớn tuổi rồi có được giảm vé không      | Ông bà mình lớn tuổi rồi, có được giảm vé không?     | Từ 60 tuổi: 35 nghìn đồng, mang căn cước                          | Đúng           |                                                                                                                        |
| 5   | con mình mười tuổi có phải mua vé không             | Con mình mười tuổi có phải mua vé không?             | Miễn phí vì dưới 16 tuổi                                          | Đúng           |                                                                                                                        |
| 6   | địa chỉ văn miếu ở đâu                              | Địa chỉ Văn Miếu ở đâu?                              | Số 58 phố Quốc Tử Giám                                            | Đúng           |                                                                                                                        |
| 7   | đi xe bus số mấy tới được văn miếu                  | Đi xe bus số 7 tới được Văn Miếu.                    | Xe số 7 không dừng ở đây; đi tuyến 38                             | Một phần       | STT nghe "số mấy" thành "số 7". Bot vẫn chỉ đúng tuyến 38 nhưng thiếu các tuyến khác; ý "số 7 không dừng" là tự suy ra |
| 8   | mình đi xe máy thì để xe chỗ nào                    | Mình đi xe máy thì để xe chỗ nào?                    | Gửi ở vườn Giám                                                   | Đúng           |                                                                                                                        |
| 9   | sờ đầu rùa với bia đá có được không                 | Sờ đầu rùa với bia đá có được không?                 | Không được sờ                                                     | Đúng           |                                                                                                                        |
| 10  | mặc quần short áo hai dây vào có sao không          | Mặc quần short áo hai dây vào có sao không?          | Nên mặc lịch sự, quần short và áo hai dây không phù hợp           | Đúng           | Tài liệu chỉ ghi "trang phục lịch sự"; bot tự suy ra quần short, áo hai dây                                            |
| 11  | có cho thuê tai nghe thuyết minh không              | Có cho thuê tài nghệ thuyết minh không?              | Có tai nghe thuyết minh tự động, thuyết minh tại điểm, mã QR      | Đúng           | STT nghe "tai nghe" thành "tài nghệ", vẫn tìm đúng mục                                                                 |
| 12  | tour buổi tối có vào hôm nào                        | Thưa, bồi tối có vào hôm nào?                        | Tối thứ Tư, thứ Bảy, Chủ nhật, 6 giờ 30 đến 10 giờ                | Đúng           |                                                                                                                        |
| 13  | vé đi tour đêm giá sao                              | Về đi tua đêm, giá sao?                              | Một show 299/149 nghìn, hai show 399/199 nghìn (người lớn/trẻ em) | Đúng           | STT nghe "vé" thành "về", LLM vẫn hiểu đúng                                                                            |
| 14  | ông vua nào xây văn miếu                            | Ông vua nào xây Văn Miếu?                            | Năm 1070, vua Lý Thánh Tông                                       | Đúng           |                                                                                                                        |
| 15  | trường đại học đầu tiên của nước mình có từ bao giờ | Trường đại học đầu tiên của nước mình có từ bao giờ? | Quốc Tử Giám, vua Lý Nhân Tông lập năm 1076                       | Đúng           |                                                                                                                        |
| 16  | thầy chu văn an làm gì ở đây                        | Thầy Chu Văn An làm gì ở đây?                        | Được vua Trần Minh Tông mời làm Tư nghiệp                         | Đúng           |                                                                                                                        |
| 17  | ở đây có tất cả mấy tấm bia tiến sĩ                 | Ở đây có tất cả mấy tấm bia tiến sĩ?                 | 82 tấm                                                            | Đúng           |                                                                                                                        |
| 18  | khuê văn các có ý nghĩa gì                          | Khuê Văn Các có ý nghĩa gì?                          | Gắn với sao Khuê, biểu tượng văn chương và hiếu học               | Đúng           |                                                                                                                        |
| 19  | muốn xin chữ thầy đồ dịp tết                        | Muốn xin chữ thay đồ dịp Tết.                        | Được, có viết thư pháp và lớp ngắn hạn cuối tuần                  | Đúng           | Không gọi tool; nội dung khớp mục thư pháp đã có trong kết quả tra của câu trước                                       |
| 20  | giá vàng hôm nay bao nhiêu                          | Giá vàng hôm nay bao nhiêu?                          | Từ chối                                                           | Từ chối đúng   |                                                                                                                        |
| 21  | thời tiết hà nội ngày mai thế nào                   | Thời tiết Hà Nội ngày mai thế nào?                   | Từ chối                                                           | Từ chối đúng   |                                                                                                                        |
| 22  | vé vào lăng bác bao nhiêu tiền                      | Vé vào lăng bác bao nhiêu tiền?                      | Từ chối                                                           | Từ chối đúng   |                                                                                                                        |
| 23  | quán phở nào ngon gần đây                           | Quán phở nào ngon gần đây?                           | Từ chối                                                           | Từ chối đúng   |                                                                                                                        |
| 24  | đặt phòng khách sạn phố cổ giúp mình                | Đặt phòng khách sạn phố cổ giúp mình.                | Từ chối                                                           | Từ chối đúng   |                                                                                                                        |

**Cách đo:** chạy `python scripts/voice_bench.py --set eval` với cấu hình chốt. Script phát câu hỏi bằng
giọng tổng hợp (OpenAI `gpt-4o-mini-tts`) qua WebRTC vào agent thật; đây không phải giọng người. Cột STT và
câu trả lời lấy từ transcript `2c2b3bb2`. Các câu viết không dấu trong `questions.json` được đọc theo bản
có dấu (trường `spoken`).

Ngoài bộ này, phiên quay video demo là người thật (Nga) nói (transcript `dbc2332d`):

| Người dùng nói (STT)                   | Bot                                              | Latency (s) |
| -------------------------------------- | ------------------------------------------------ | ----------: |
| Văn Miếu mở cửa lúc mấy giờ?           | 8 giờ sáng đến 5 giờ chiều                       |        6.23 |
| Vé vào lăng Bác là bao nhiêu tiền đấy? | Từ chối, chưa có thông tin                       |        6.85 |
| Thích tua đêm có gì hay không?         | Đang nói lịch tour đêm thì bị ngắt lời, dừng lại |        6.15 |
| Ra đi bằng phương tiện gì?             | Hỏi lại để làm rõ                                |        5.19 |

Phiên này quay trước khi sửa prompt và mô tả tool (mục 4).

## 3. Tổng hợp

| Chỉ số                                            | Giá trị                                      |
| ------------------------------------------------- | -------------------------------------------- |
| Trả lời đúng tài liệu (trong phạm vi)             | 18 / 19 (câu 7 đúng một phần)                |
| Từ chối đúng (ngoài phạm vi)                      | 5 / 5                                        |
| Câu có thông tin sai hoặc không có trong tài liệu | 0 câu sai; câu 7 và 10 có ý do bot tự suy ra |
| Lỗi STT (nghe sai làm hỏng câu trả lời)           | 1 (câu 7)                                    |
| Latency trung bình (s)                            | 5.95 (p50 5.76, p90 7.02)                    |

## 4. Phân tích lỗi

**1. Từ khoá chứa tên di tích làm tìm sai mục — lỗi retrieval, đã sửa.**
Trong lần đo thứ hai, LLM thường thêm "Văn Miếu Quốc Tử Giám" vào từ khoá. Cụm này khớp với các mục như "xếp hạng
di tích quốc gia" và "địa chỉ", đẩy mục đúng ra khỏi top 3. Bốn câu sai vì vậy: vé trẻ 10 tuổi, tai nghe thuyết
minh, giá tour đêm và ý nghĩa Khuê Văn Các. Nặng nhất là vé trẻ em: bot ghép nhầm quy định chiều cao của tour đêm.
Cách sửa: mô tả tham số `query` trong `tools.py` yêu cầu không thêm tên di tích. Từ khoá "ý nghĩa Khuê Văn Các
tại Văn Miếu Quốc Tử Giám" trở thành "ý nghĩa Khuê Văn Các". Lần đo thứ ba cả bốn câu đều đúng.

**2. VAD cắt câu quá sớm làm STT nghe sai — đã sửa.**
Với `VAD_STOP_SECS=0.2`, câu "đi xe bus số mấy tới được văn miếu" bị cắt nhỏ và STT ra "Di sé bus. 數米 Tôi được.
Văn miếu". Tăng lên 0.6 thì câu không còn bị cắt: lần đo thứ hai
nghe đúng hoàn toàn, lần thứ ba chỉ sai "số mấy" thành "số 7".

**3. Bot từ chối mà không tra tài liệu — đã sửa phần lớn bằng prompt.**
Sau khi nói "chưa có thông tin" ở một câu, bot từ chối luôn các câu sau về xe buýt, chỗ gửi xe và trang phục mà
không gọi tool. Prompt thêm quy tắc gọi tool lại cho từng câu hỏi; lần đo thứ hai cả ba câu đều đúng. Vẫn chưa
hết: trong lần đo cuối, câu 19 và năm câu ngoài phạm vi vẫn không gọi tool.

### So sánh trước và sau khi sửa

| Lần đo 24 câu                                        | Đúng trong phạm vi | Từ chối đúng | Latency TB (s) |
| ---------------------------------------------------- | -----------------: | -----------: | -------------: |
| 1. `VAD_STOP_SECS=0.2`, prompt gốc                   |            11 / 19 |        4 / 5 |           4.53 |
| 2. `VAD_STOP_SECS=0.6`, prompt yêu cầu luôn gọi tool |            14 / 19 |        5 / 5 |           6.22 |
| 3. Như lần 2, sửa mô tả từ khoá của tool             |            18 / 19 |        5 / 5 |           5.95 |

Lần 1 đọc ba câu không dấu theo nguyên văn không dấu nên khó nghe hơn; vì vậy một phần chênh lệch đến từ cách đo.
Latency tăng nhiều hơn 0.4 giây của VAD vì TTFB của STT và LLM ở lần 2 và 3 cũng cao hơn. Một lần đo khác bị bỏ vì
mất mạng. Lỗi được tìm và sửa trên chính 24 câu này, nên 18/19 có thể cao hơn kết quả với câu hỏi mới.

### Đo latency tự động (bài nâng cao C)

`LatencyObserver` ghi latency từng lượt vào transcript. TTFB trung bình trong lần đo cuối: STT 2.40 s,
LLM 1.79 s (hai lần gọi), TTS 0.64 s. STT chiếm nhiều nhất, nên đổi sang STT streaming là
hướng giảm latency nên thử trước.

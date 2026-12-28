# protocol_lock.md — h02n1_paired_benchmarking_laptops — soạn ngày 2026-12-24 (bản nộp reviewer loạt s2 vòng 1, CHƯA được duyệt)

> Producer viết, Reviewer duyệt (cổng `protocol`) TRƯỚC khi chạy, Worker chạy đúng nguyên văn. Sau khi có dữ liệu không
> sửa file này; thay đổi là một bản bổ sung có ngày, phải duyệt lại. Mã P1-P7 là rubric của Reviewer.
> Nhãn tạp chí: "Q2 user exception" (`00_meta/venue_lock.json`). Chưa có gì được đo trên máy nào. Bản này sửa sáu điểm F1-F6
> của `06_reviews/review_protocol_round1.md` và áp dụng lệnh NO-QUESTIONS-1; bảng Trước → Sau ở Phụ lục E.
> Vòng 3 chỉ sửa bốn điểm N1, N2, phần còn lại của F4 d, N3 của `06_reviews/review_protocol_round2.md`; từng dòng đổi ở Phụ lục F. Loạt s2 chỉ sửa điểm N4: Phụ lục G.

## Tóm tắt cho anh (tiếng Việt thường)

- **Anh không phải làm gì và không còn câu hỏi nào.** Theo lệnh của anh (NO-QUESTIONS-1), mọi chỗ còn ngỏ đã lấy phương án mặc
  định, ghi ở mục 0.4.
- **Đo cái gì.** Cho cùng một chương trình chạy "so với chính nó" (đáp án đúng là: không khác nhau) theo ba cách bố trí: lần lượt,
  xen kẽ ngẫu nhiên, và hai bên chạy cùng lúc. Cách nào báo sai ít hơn thì cách đó tốt hơn. Thêm một phép thử có đáp án biết
  trước: bên B cố ý làm nhiều hơn đúng 5% việc.
- **Đo trên máy nào.** Đường chính chỉ dùng chiếc Mac M3 Pro đang mở repo này, do agent tự bấm chạy: 6 buổi, mỗi buổi khoảng 40
  phút, khoảng 4,2 giờ máy, trải trên ít nhất 3 ngày. Trần cứng: 8 buổi, 3 lượt kiểm dụng cụ, 10,33 giờ máy, 0 đồng.
- **Laptop Y545** là phần mở rộng tuỳ chọn. Nó chỉ chạy nếu có người ngồi ở máy đó gõ lệnh. Không ai chạy thì nghiên cứu vẫn
  xong, không có bước nào chờ, không con số nào đổi.
- **Một máy thì đỡ được gì.** Kết quả sẽ đúng cho chiếc Mac này, trong những ngày đã đo. Nó không nói được gì về "laptop nói
  chung", về Windows hay về CPU Intel. Bài báo, nếu có, phải ghi đúng như vậy.
- **Không cần và không làm.** Không quyền Admin, không sudo, không cài gì vào hệ thống, không đổi thiết lập nào. Không dùng một
  dòng mã, một ngưỡng hay một số đo nào của cách đo H02 cũ.
- **Chắc là đo được chưa.** Trước buổi đầu có một lượt "kiểm dụng cụ" khoảng 8 phút, 14 phép kiểm có ngưỡng bằng số. Trượt một
  phép thì không buổi nào được tính. Không ai hứa được là không có buổi hỏng; cái được khoá là buổi hỏng được ghi thế nào, được
  chạy bù mấy lần, và khi nào dừng hẳn.
- **Kết quả có thể là gì (viết trước khi đo).** (a) chạy cùng lúc sai ít hơn; (b) chạy cùng lúc sai nhiều hơn; (c) hai cách ngang
  nhau trong phạm vi 1,5 lần; (d) không kết luận được. Hai nguồn đã đọc đều dự đoán (c) khi máy yên. Với (c) bài báo chỉ là một
  bài xác nhận trên một máy; với (d) tôi đề nghị dừng, không viết bài.
- **Phép thử chắc tới đâu.** Theo mô phỏng: khi thật ra không có khác biệt, phép thử báo nhầm "có khác" với xác suất từ 0,031 đến
  0,039 (mức công bố: không quá 0,05). Khi một cách sai gấp đôi cách kia, phép thử bắt được với xác suất 0,94 đến 1,00. Khi chỉ
  gấp 1,5 lần thì chỉ bắt được với xác suất 0,51 đến 0,75; đây là điểm yếu của một nghiên cứu nhỏ, tôi nói trước.

## 0. Từ dùng, khác gì cách đo cũ, bài chưa đọc được, máy và các mặc định

### 0.1 Từ dùng

- **Phiên bản A, B**: hai bên được so. Ở phép "A/A" hai bên giống hệt. Ở phép "tiêm 5%" bên B chạy số vòng lặp bằng 1,05 lần bên A.
- **Lượt (trial)**: một tiến trình Python mới, làm nóng rồi chạy N vòng lặp có bấm giờ. Mỗi lượt cho một thời gian T (nano giây).
- **Phép so (comparison)**: 10 lượt cho A và 10 lượt cho B theo một cách bố trí, cho ra một ước lượng tỉ số B/A và một khoảng tin cậy.
- **Ba cách bố trí**: SEQ (lần lượt: 10 lượt của một bên rồi 10 lượt của bên kia), RMIT (xen kẽ: 10 khối, mỗi khối một lượt A và
  một lượt B theo thứ tự ngẫu nhiên), DUET (cặp đồng bộ: 10 cặp, mỗi cặp một lượt A và một lượt B bắt đầu cùng lúc).
- **Bộ ba (triple)**: cùng một phép so được làm bằng cả ba cách bố trí, nối tiếp nhau, thứ tự ngẫu nhiên. Đây là đơn vị phân tích.
- **Buổi (session)**: 15 bộ ba trên một máy, khoảng 40 phút.
- **Sai số e**: ước lượng trừ đi đáp án đúng, trên thang log. Với A/A đáp án đúng là 0.
- **Kiểm dụng cụ (instrument check, IC)**: lượt chạy thử ngắn, không tính vào kết quả, để chứng minh cách đo chạy đúng.
- **Đường chính / phần mở rộng**: đường chính là chiếc Mac, do agent chạy, và là thứ duy nhất quyết định kết cục của nghiên cứu.
  Phần mở rộng là chiếc Y545, chỉ có nếu một người tự chạy; nó được báo cáo riêng và không đổi được gì ở đường chính.
- **YÊN / CÓ NGƯỜI / NỀN BẬN**: ba nhãn mô tả tình trạng máy trong một bộ ba, gắn SAU khi đo từ số ghi được (mục 0.5). Không ai
  sắp đặt chúng.

### 0.2 Khác cách đo cũ ở đâu (lệnh H02N1-METHOD-1, điều 1)

| Điểm | Cách đo cũ của H02 (cấm, chỉ lưu trữ) | Giao thức này |
|---|---|---|
| Đại lượng | thời gian tuyệt đối của runtime suy luận, so giữa các phiên bản và các máy | sai số của một ước lượng tỉ số so với đáp án đúng do thiết kế tạo ra (A/A = 0; tiêm = ln(N_B/N_A)) |
| Nhiễu của máy | là lý do huỷ: máy phải yên, có bước soak và ngưỡng trôi | là đối tượng nghiên cứu: tải nền, nhiệt, tiến trình lạ KHÔNG bao giờ là lý do huỷ |
| Can thiệp vào máy | tắt dịch vụ, đổi lịch Defender, tắt tăng tốc CPU bằng quyền Admin | không đổi thiết lập nào; chỉ đọc trạng thái |
| Mã | `h02_cross_hardware_latency/harness/` | mã mới viết từ đầu, chỉ dùng thư viện chuẩn Python, nằm trong `02_experiments/scripts/` của đề tài này |
| Ngưỡng | prereg, soak, S3/S3b | ngưỡng ở file này, mỗi số có lệnh Python trong `protocol_evidence/`; không số nào lấy từ dữ liệu H02 cũ |
| Tải | ONNX Runtime, OpenVINO, mô hình tải về | 5 tải dùng thư viện chuẩn (SQLite trong RAM, JSON, zlib, SHA-256, vòng lặp Python); không tải gì về |

Cam kết kiểm được bằng máy: không script nào import, đọc hay gọi thứ gì dưới `h02_cross_hardware_latency/`; pre-flight có dòng
`grep` cho việc này (P5). Không lệnh nào trong file này chạy thứ gì trong thư mục đó. Số liệu H02 cũ không được dùng làm đầu vào
cho bất kỳ ngưỡng, cỡ mẫu hay phân tích nào ở đây: `pl_calc.py`, `pl_power_sim.py`, `pl_size_sim.py` không đọc file nào;
`pl_size_summary.py` chỉ đọc stdout của `pl_size_sim.py`.

### 0.3 Bài 10.1145/3838807 (TOSEM, 2026-08-14) CHƯA đọc được toàn văn

- Đã thử: tải bản mở hợp pháp, tìm bản arXiv, tìm trên web, mở trang nhà xuất bản (HTTP 403, một lần, không thử lối khác). Nhật ký:
  `protocol_evidence/tosem_3838807_access_stdout.txt`. Chỉ đọc được tóm tắt do Crossref cung cấp (in nguyên văn trong file đó).
- Điều tóm tắt cho biết, và hệ quả tôi tự nhận: bài đó đánh giá 29 cấu hình đo trên năm môi trường, trong đó có "a personal laptop",
  và cách làm của họ là kiểm soát "hardware optimizations, system settings, and runtime options". Vậy **"đo trên laptop cá nhân"
  không còn là điểm mới**; câu "không bài nào đo trên laptop" trong hồ sơ trước của tôi chỉ đúng với bốn bài đã đọc trọn.
- Chưa biết (UNREAD): họ có so ba cách bố trí thời gian hay không, có A/A hay không, laptop của họ ở trạng thái nào.
- Giao thức giữ trung thực mà không cần bài đó bằng ba điều: (1) không ngưỡng, không lựa chọn thiết kế nào ở đây dựa vào nội dung
  bài đó; (2) tính đúng của phép đo ở đây đứng trên đáp án biết trước, không đứng trên độ mới; (3) bản thảo không được viết câu
  nào về bài đó ngoài nội dung tóm tắt, và không được nhận "đầu tiên trên laptop", cho tới khi có người đọc trọn. Nếu đọc trọn mà
  thấy họ đã so ba cách bố trí trên laptop không chỉnh thiết lập thì RQ1 bị xoá theo luật PRIOR-ART-FIRST bước 3.
- Mặc định đã lấy theo NO-QUESTIONS-1: không chờ ai đưa PDF. Rủi ro còn lại, nói thẳng: nếu bài đó trùng thì các buổi đo cho RQ1
  là công bỏ đi; điều này sẽ được ghi trong hồ sơ gửi investor và trong bản thảo.

### 0.4 Máy, và các mặc định đã lấy theo NO-QUESTIONS-1

Bản ghi nguồn: `research_pipeline/NEEDS_USER.md`, mục NO-QUESTIONS-1, điểm 1 và đoạn "NOT changed". Không bước nào dưới đây chờ
một câu trả lời.

| Chỗ còn ngỏ ở bản vòng 1 | Mặc định đã lấy | Hệ quả trong file này |
|---|---|---|
| Mac M3 Pro có được dùng làm máy đo không | được; kiểm dụng cụ và các buổi do agent bấm chạy trên Mac đã được duyệt | Mac là đường chính; họ kiểm định chính có đúng một phép (mục P1) |
| Bốn câu về trạng thái Y545 (H02N1-HOST-1) | không cần cho đường chính | Y545 chỉ là phần mở rộng; nếu có người chạy thì `01_state_check.py` đọc và ghi nhãn trạng thái, không ai phải trả lời trước |
| Job "auto commit changes" có tạm dừng được không | không tạm dừng | dữ liệu buổi đang chạy nằm ở thư mục tạm ngoài repo, chỉ chép vào repo khi đã xong và đã có mã băm; hoạt động của job là một phần trạng thái thường ngày của máy và được ghi lại qua số đo tải |
| Anh có dùng Y545 hằng ngày không | không còn cần | không còn lịch "buổi để yên / buổi đang dùng" do người sắp đặt (mục 0.5) |
| PDF của bài 10.1145/3838807 | không có | bài đó ghi UNREAD (mục 0.3) |
| Trần số buổi và giờ máy | lấy như đã đề nghị | mỗi máy 8 buổi, 3 lượt IC, 10,33 giờ; cả hai máy nếu phần mở rộng chạy: 16 buổi, 6 lượt IC, 20,67 giờ (`protocol_evidence/pl_calc_stdout.txt#H-CAP-1`, `#H-CAP-2`) |

**Trạng thái của Mac.** `01_state_check.py` đọc, không đổi gì: phiên bản macOS, tên CPU, số nhân, bộ nhớ, nguồn điện, `lowpowermode`
của `pmset`, phiên bản Python. Các lệnh này đã được thử là có tồn tại trên máy này và không cần quyền gì
(`protocol_evidence/mac_readonly_commands_stdout.txt`). Dòng `powermode` không có trên máy này
(`protocol_evidence/mac_round2_docs_stdout.txt`, dòng cuối); nếu có thì được ghi, không có thì ghi `ABSENT`.

**Luật "đổi trạng thái"** (cho cả hai máy). Buổi tính đầu tiên của một máy khoá dấu vân tay tham chiếu. Mac: `lowpowermode`, phiên
bản macOS, phiên bản Python, mã băm bộ script. Y545: kiểu khởi động của DPS và của wuauserv, GUID gói điện, chỉ số tăng tốc CPU
khi cắm sạc, `ScanScheduleDay`, trạng thái các tác vụ Defender, giá trị tạm dừng cập nhật, phiên bản Windows, phiên bản Python, mã
băm bộ script. Buổi sau có dấu vân tay khác vẫn được chạy và giữ, gắn cờ `state_changed = 1`. Nếu mục đổi là phiên bản hệ điều
hành, phiên bản Python, hoặc (Y545) chỉ số tăng tốc CPU thì buổi đó bị REFUSED loại "phương pháp" và phải chạy lại kiểm dụng cụ
(tính vào trần 3 lượt) trước buổi kế tiếp. Phân tích chính gộp mọi buổi của máy; phân tích độ nhạy S3 bỏ các buổi có cờ.

**Phần mở rộng Y545 — chỉ dành cho một người ngồi ở máy đó; không ai trong quy trình chờ việc này.** Bước 0, chỉ đọc, PowerShell
thường (không "Run as administrator"):

```
sc.exe qc DPS
sc.exe query DPS
sc.exe qc wuauserv
sc.exe query wuauserv
powercfg /getactivescheme
powercfg /qh SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE
Get-MpPreference | Select-Object ScanScheduleDay
Get-ScheduledTask -TaskPath '\Microsoft\Windows\Windows Defender\' | Select-Object TaskName, State
reg query "HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings" /v PauseUpdatesExpiryTime
python -c "import sys,struct;print(sys.version.split()[0],struct.calcsize('P')*8)"
git --version
```

Cách đọc (dạng chữ của Windows tiếng Anh; CHƯA ai kiểm trên Y545, chữ khác thì giữ nguyên):

| Lệnh | Dòng cần nhìn | Nghĩa "mặc định" | Nghĩa "đã chỉnh cho H02" |
|---|---|---|---|
| `sc.exe qc DPS` | `START_TYPE` | `2 AUTO_START` | `4 DISABLED` |
| `sc.exe query DPS` | `STATE` | `4 RUNNING` | `1 STOPPED` |
| `sc.exe qc wuauserv` | `START_TYPE` | `3 DEMAND_START` | `4 DISABLED` |
| `powercfg /qh ...` | `Current AC Power Setting Index` | khác `0x00000000` (hồ sơ ghi trước đây là `0x00000002`) | `0x00000000` = tăng tốc CPU tắt |
| `Get-MpPreference` | `ScanScheduleDay` | `0` (giá trị gốc không có trong hồ sơ: UNVERIFIED) | `8` |
| `Get-ScheduledTask` | cột `State` | `Ready` | `Disabled` |
| `reg query ...` | giá trị ngày | báo không tìm thấy giá trị | có ngày `2027-01-01...` = cập nhật đang tạm dừng |
| `python -c ...` | hai số, ví dụ `3.11.4 64` | phiên bản từ 3.10 trở lên và số thứ hai là `64` | — |

Lệnh nào báo "Access is denied" thì ghi `UNREADABLE`; không mở cửa sổ Admin để đọc lại. Nguồn của cột "đã chỉnh":
`h02_cross_hardware_latency/HOST_ACTIONS_LOG.md` mục 1-2 và `h02_cross_hardware_latency/HANDOVER_H02_2026-12-10.md` mục 4 (chỉ đọc
hồ sơ, không chạy gì trong thư mục đó). Đường dẫn registry là hiểu biết chung của tôi, UNVERIFIED trên máy này. Y545 được đo
đúng như nó đang là và được mô tả bằng đúng các giá trị đọc được; không bước nào yêu cầu hoàn tác hay đổi gì.

### 0.5 Ai bấm chạy trên Mac, "tình trạng sử dụng" là gì khi không có người, và agent được làm gì trong buổi

1. **Ai bấm chạy.** research-worker khởi chạy `03_session.py` trên Mac bằng một lệnh chạy nền, rồi không chạy lệnh nào khác trên
   máy này cho tới khi nhận thông báo lệnh đã kết thúc. Mỗi lần chỉ một buổi (file khoá chặn buổi thứ hai).
2. **Không ai chọn giờ theo tải.** Worker bắt đầu buổi kế tiếp ngay khi được giao và pre-flight đạt. Không agent nào xem tải của
   máy để chọn lúc bắt đầu, và pre-flight không có điều kiện nào về tải. Không agent nào tạo tải để "làm máy bận"; tải nhân tạo
   là thiết kế của bài khác và không phải câu hỏi ở đây.
3. **Việc khác trên Mac trong buổi.** Việc của anh trên máy, phiên chính của orchestrator (vẫn mở trong lúc chờ), các agent khác
   mà pipeline giao cho đề tài khác, job auto commit, dịch vụ của macOS: không bắt buộc, không cấm. Đó là đời sống bình thường của
   chiếc máy này và là thứ được nghiên cứu. Chúng được GHI LẠI, không được sắp đặt.
4. **Việc bị cấm trong buổi** (với mọi agent): sửa, `git pull`, checkout hay commit làm đổi file dưới `02_experiments/scripts/` hoặc
   `03_derived/` của đề tài này; chạy `02`, `03`, `04` hay `compute_metrics.py` của đề tài này. Luật V6 và file khoá bắt các việc này.
5. **Số được ghi**, bốn lần mỗi bộ ba (cùng lúc với bốn lần đọc nguồn điện), đều đọc ở quyền người dùng, không ghi tên tiến
   trình nào: tải trung bình 1 phút (`os.getloadavg`); tổng %CPU của mọi tiến trình khác trừ tiến trình của buổi đo
   (`ps -A -o pid=,pcpu=`); số tiến trình khác có %CPU từ 50 trở lên; số giây kể từ lần gõ phím hoặc rê chuột gần nhất
   (Mac: `HIDIdleTime` của `ioreg -c IOHIDSystem`; Y545: `GetLastInputInfo`). Các lệnh Mac này có tồn tại trên máy
   (`protocol_evidence/mac_round2_docs_stdout.txt`). Đọc không được thì ghi `NA`; không ngưỡng huỷ nào dùng các số này.
6. **Nhãn của một bộ ba**, gắn khi phân tích, theo đúng thứ tự: `CÓ NGƯỜI` nếu số giây không có thao tác nhỏ nhất trong bốn lần đọc
   dưới 120; nếu không thì `NỀN BẬN` nếu trung vị tổng %CPU của tiến trình khác từ 100 trở lên (một nhân,
   `protocol_evidence/pl_calc_stdout.txt#CLASS`); còn lại là `YÊN`; thiếu số thì `KHÔNG RÕ`. Các nhãn chỉ dùng để chia nhóm mô tả.
   Nhóm nào có dưới 12 bộ ba A/A hợp lệ thì chỉ báo số đếm, không báo tỉ số (`#CLASS`).
7. **Điều không hứa được.** Không ai biết trước sẽ có bao nhiêu bộ ba `CÓ NGƯỜI` hay `NỀN BẬN`. Nếu chiếc Mac yên suốt các buổi
   thì dữ liệu không nói được gì về lúc máy bận, và hai nguồn đã đọc dự đoán kết cục "ngang nhau". Bài phải ghi đúng số bộ ba của
   từng nhãn.

## P1. Mô hình và giả thuyết

### Câu hỏi nghiên cứu và câu gốc

- **RQ1.** Trên một máy tính xách tay để ở trạng thái chủ máy đang dùng, sai số của một phép so A/A lớn tới đâu dưới ba cách bố
  trí SEQ, RMIT, DUET; DUET có sai ít hơn SEQ không; và nếu có thì mức giảm có tới 1,5 lần không?
- **RQ2.** Trong một cặp DUET, nhiễu có đánh đều hai bên không, (a) trên CPU nhân lai không ghim được nhân (Mac M3 Pro; đường
  chính) và (b) trên hai nhân đã ghim dưới dịch vụ nền của Windows (Y545; chỉ khi phần mở rộng chạy)?
- Câu gốc, đúng mức của nó: mức neo là YẾU, tôi đã nhận điều này (điểm M1,
  `h02_cross_hardware_latency/pivot_2026-12-23/producer_H02_N1_revised_2026-12-23.md` mục 1). Câu gần nhất, chép từ
  `h02_cross_hardware_latency/pivot_2026-12-23/evidence/N1_revised_log.txt` PART 2: T. Drozdík, "Asynchronous Duet Benchmarking",
  luận văn thạc sĩ, Đại học Charles, 2023, https://dspace.cuni.cz/handle/20.500.11956/179689, mục hướng tiếp: "We did not examine
  the synchronized interference of benchmarks in depth." (cho RQ2) và "More measurements could also examine the required number of
  runs to achieve reasonable accuracy." (cho RQ1). Số trang do reviewer dò trong PDF, tôi chưa tự mở lại: trang in 41 và 40
  (`06_reviews/review_protocol_round1.md` ghi nhận G3). Đây là luận văn, chưa qua phản biện. Đề tài đi tiếp theo ngoại lệ của anh
  (H02N1-GO-1), không phải vì luật câu gốc đã đạt.
- Giới hạn của câu trả lời cho RQ1 (ghi nhận G2 của reviewer): kết cục ADV chỉ đỡ câu "DUET sai ít hơn SEQ trên máy này". Bản thảo
  chỉ được viết "ít hơn từ 1,5 lần" khi cận dưới của khoảng ở P1 từ 1,5 trở lên; nếu không thì ghi ước lượng và khoảng, không ghi "có".

### Mô hình

Một lượt cho thời gian `T = W · τ · exp(u)`, với `W` số vòng lặp, `τ` thời gian một vòng khi máy không bị quấy, `u` nhiễu của máy
tại thời điểm chạy. Với phép so có `N_A`, `N_B` vòng: `ln T_B − ln T_A = ln(N_B/N_A) + (u_B − u_A)`. Ba cách bố trí khác nhau ở
đúng một chỗ: `u_A` và `u_B` được lấy cách nhau bao xa về thời gian (SEQ: khoảng nửa phút; RMIT: vài giây; DUET: cùng lúc). Nếu
nhiễu trôi chậm và đánh đều hai bên thì `u_B − u_A` nhỏ dần từ SEQ tới DUET. Nếu hai tiến trình chạy cùng lúc giành nhau nhân mạnh
thì `u_A`, `u_B` ngược dấu và DUET tệ đi. Cả hai hướng đều đo được vì đáp án `ln(N_B/N_A)` biết trước.

```
research-worker khởi chạy (Mac)  hoặc  một người gõ lệnh (Y545, phần mở rộng)
      │
03_session.py (tiến trình cha: lịch ngẫu nhiên có hạt giống, đọc nguồn điện và tải, đồng hồ canh 68 phút, ghi checkpoint)
      │  mỗi bộ ba = SEQ, RMIT, DUET theo thứ tự ngẫu nhiên, cùng một tải, cùng N_A và N_B
      ├── SEQ : A A A A A A A A A A  B B B B B B B B B B      (bên nào trước: ngẫu nhiên)
      ├── RMIT: (A B)(B A)(A B) ...  10 khối, thứ tự trong khối ngẫu nhiên
      └── DUET: [A‖B][A‖B] ...       10 cặp, hai tiến trình con nhận lệnh GO cùng lúc
                 │
      h02n1_child.py (một lượt): [ghim nhân, chỉ Windows] → dựng dữ liệu → làm nóng → in READY → chờ GO
                 → bấm giờ N vòng (perf_counter_ns, process_time_ns) → in một dòng JSON có mã kiểm công việc
      │
hệ điều hành: bộ lập lịch, dịch vụ nền, việc của người dùng và của các agent khác  →  CPU: nhiệt, nhân mạnh / nhân tiết kiệm
```

### Giả thuyết, biến, ước lượng

- **Y** (biến đo): sai số `e = θ̂ − ln(N_B/N_A)`, không thứ nguyên (thang log tự nhiên). Số đo gốc: `T` tính bằng nano giây.
- **X** (can thiệp): cách bố trí L ∈ {SEQ, RMIT, DUET}, đổi bên trong mỗi bộ ba; loại cặp ∈ {A/A, tiêm 5%}.
- **Z** (nhiễu) và cách khống chế:

| Biến nhiễu | Cách khống chế |
|---|---|
| Tải (5 loại) | chia khối: một bộ ba dùng một tải cho cả ba cách bố trí; mỗi buổi mỗi tải có 2 bộ ba A/A và 1 bộ ba tiêm |
| Trạng thái máy theo thời gian | chia khối: ba cách bố trí của một bộ ba chạy nối nhau trong khoảng 2,5 phút; thứ tự ba cách ngẫu nhiên (6 hoán vị) |
| Bên nào chạy trước | ngẫu nhiên có hạt giống ở cả ba cách (SEQ: khối nào trước; RMIT: trong từng khối; DUET: ai được khởi chạy và nhận GO trước) |
| Nhân CPU | Mac: không ghim được, cả ba cách đều không ghim. Y545: hai CPU logic cố định thuộc hai nhân vật lý khác nhau; lượt đơn nhận ngẫu nhiên một trong hai, cặp DUET chia ngẫu nhiên |
| Máy có người dùng hay có việc nền không | KHÔNG khống chế và không sắp đặt; ghi bốn lần mỗi bộ ba, gắn nhãn sau (mục 0.5); chỉ dùng để mô tả |
| Giờ trong ngày | không khống chế; không quá 2 buổi một ngày, cách nhau ít nhất 60 phút; giờ bắt đầu được ghi |
| Trạng thái thiết lập của máy | không đổi; đọc ở đầu mỗi buổi; đổi thì gắn cờ (mục 0.4) |
| Khởi động lạnh của tiến trình | mỗi lượt làm nóng 25% số vòng rồi mới bấm giờ; giống nhau ở cả ba cách; IC6 kiểm |
| Khác biệt giữa các lần khởi chạy Python | `PYTHONHASHSEED=0`, cùng một trình thông dịch, cùng tham số cho A và B |
| DUET chạy hai tiến trình cùng lúc nên nhiệt và nhân được cấp khác hai cách kia | KHÔNG khống chế được; đây là thuộc tính của cách bố trí, được ghi là giới hạn |

- **Ước lượng trong một phép so** (R = 10; `x_i = ln T_A,i`, `y_i = ln T_B,i`):
  - SEQ và RMIT: `θ̂ = ȳ − x̄`; `SE = sqrt(s_x²/R + s_y²/R)` với `s²` dùng `ddof = 1`; bậc tự do Welch–Satterthwaite; khoảng 95%
    `θ̂ ± t(0,975; df) · SE`.
  - DUET: `d_j = y_j − x_j`; `θ̂ = d̄`; `SE = s_d/√R` với `ddof = 1`; `df = R − 1 = 9`.
  - Ở cả ba cách `θ̂` đều là hiệu hai trung bình log, nên kết quả chính chỉ phản ánh cách bố trí thời gian, không phản ánh cách tính.
- **Ước lượng chính, tính riêng cho từng máy**: `ρ = MAE_SEQ / MAE_DUET`, với `MAE_L = (1/n) · Σ_c |e_c,L|`, tổng lấy trên `n` bộ ba
  A/A hợp lệ của máy đó (mẫu số là `n`, không trừ bậc tự do vì đáp án đúng đã biết). `ρ > 1` nghĩa là SEQ sai nhiều hơn DUET.
- **H0**: `ρ = 1` (hai cách bố trí sai như nhau). **H1**: `ρ ≠ 1` (hai phía).
- **Họ kiểm định chính có đúng một phép: `ρ` của Mac.** Số phép không phụ thuộc việc Y545 có chạy hay không, có bị loại giữa
  chừng hay không. `ρ` của Y545, nếu có, được tính và xếp nhãn theo cùng luật nhưng nằm ngoài họ, ghi là phần mở rộng thăm dò.
- **Vì sao MAE chứ không phải RMSE**: chọn ở vòng 1, trước dữ liệu, và không đổi. Nhiễu trên máy cá nhân được dự đoán là theo đợt
  (đuôi nặng). `protocol_evidence/pl_power_sim_stdout.txt` cho thấy với sai số đuôi nặng tỉ số MAE phân loại đúng nhiều hơn tỉ số
  RMSE (dòng `A rho=1.500 ... dist=t4`: `stat=mae` so với `stat=rmse`), còn với sai số chuẩn thì kém hơn một chút. File đó chỉ còn
  được dùng cho đúng phép so MAE với RMSE; mức sai lầm và lực của nó đã bị thay bằng `pl_size_sim_stdout.txt` (điểm F1).

### Khoảng tin cậy của ρ và mức sai lầm (sửa điểm F1)

- **Cách lấy lại mẫu.** Trong mỗi lần lặp bootstrap, ở mỗi buổi h có `n_h` bộ ba A/A hợp lệ, rút có hoàn lại `n_h − 1` bộ ba (cùng
  bộ ba cho cả hai cách bố trí), gộp các buổi rồi tính `ρ*`. B = 10 000 lần, hạt giống 20261224, khoảng phân vị của `ln ρ*`. Buổi
  có `n_h < 2` thì các bộ ba của nó được giữ nguyên trong mọi lần lặp. Lý do rút `n_h − 1` chứ không phải `n_h`: rút `n_h` làm
  phương sai bootstrap hụt đi đúng hệ số `(n_h − 1)/n_h` (`protocol_evidence/pl_calc_stdout.txt#RESCALE`); reviewer đã đo được
  độ hụt đó ở luật vòng 1 (`06_reviews/checks/protocol_round1/revp1_size_sim_stdout.txt`, các dòng "ratio bootstrap/true"). Với
  luật mới tỉ số đó nằm trong khoảng ghi ở `protocol_evidence/pl_size_summary_stdout.txt#S-BOOT-SD`.
- **Hai mức khoảng**, chọn bằng một luật cố định trong `pl_size_sim.py` (giai đoạn A: giá trị lớn nhất trên lưới mà tỉ lệ xấu nhất
  cộng 2 sai số Monte Carlo không quá 0,045), rồi kiểm lại trên máy giả mới (giai đoạn B):
  - khoảng để xếp ADV / REV: hai phía, mức danh nghĩa 97,5% (phân vị 1,25 và 98,75);
  - khoảng để xếp EQ: hai phía, mức danh nghĩa 94% (phân vị 3 và 97).
  Dòng chọn: `protocol_evidence/pl_size_summary_stdout.txt#S-CHOICE`; phép chia phân vị: `pl_calc_stdout.txt#LEVELS`, `#B-COUNT`.
- **Mức sai lầm công bố: không quá 0,05, và con số thật của luật này trong mô phỏng là:**
  - báo nhầm "có khác" (ADV hoặc REV) khi `ρ` thật bằng 1, một máy: từ 0,0308 đến 0,0387 qua 8 tình huống (sai số chuẩn và đuôi
    nặng; các buổi đều nhau và 3 buổi yên cộng 3 buổi bận; 60 và 48 bộ ba) — `#S-FD`; riêng với 60 bộ ba: 0,0308 đến 0,0325 — `#S-FD-60`;
  - giá trị xấu nhất cộng 2 sai số Monte Carlo: 0,0414, dưới 0,05 — `#S-WORST-FD`;
  - xếp nhầm "ngang nhau" (EQ) khi `ρ` thật bằng 1,5: từ 0,0222 đến 0,0330; xấu nhất cộng 2 sai số Monte Carlo 0,0355 — `#S-FE`, `#S-WORST-FE`;
  - nếu phần mở rộng Y545 cũng chạy theo cùng luật, xác suất ít nhất một trong hai máy báo nhầm là 0,0607 đến 0,0759 — `#S-FD-TWO`.
    Con số này vượt 0,05 và đó là lý do nhãn của Y545 không thuộc họ chính: bản thảo không được gọi nhãn của Y545 là một kết luận
    đã kiểm định ở mức 0,05.
- Mô phỏng: 20 000 máy giả cho mỗi tình huống `ρ = 1` và `ρ = 1,5`, 5 000 cho các tình huống lực, B = 10 000 như luật phân tích;
  sai số Monte Carlo in trên từng dòng (khoảng 0,0012 đến 0,0014 cho tỉ lệ báo nhầm, đủ để tách 0,025 khỏi 0,04). Lệnh:
  `python3 pl_size_sim.py > pl_size_sim_stdout.txt` (khoảng 35 đến 60 phút trên 10 tiến trình; kết quả không phụ thuộc số tiến trình).
- Giới hạn của lời công bố này: nó đúng cho các phân phối đã mô phỏng (sai số của hai cách bố trí độc lập nhau, cùng phân phối giữa
  các tải). Dữ liệu thật có thể khác; bản thảo phải viết "mức danh nghĩa 97,5%, hiệu chỉnh bằng mô phỏng", không viết "α = 0,05 chính xác".

### Cỡ hiệu ứng, cỡ mẫu, lực kiểm định

- **Cỡ hiệu ứng kỳ vọng δ: không có ước lượng nào cho máy này.** Tài liệu cho hai mốc, cả hai không phải dự báo cho thiết kế này:
  (i) máy yên thì tỉ số gần 1 (Bulej và cộng sự 2020, bản arXiv 2001.05811, mục 6 trang 16; Drozdík 2023, kết luận: "the results
  were similar in the cloud and bare-metal environments"; câu trích và trang nằm ở
  `h02_cross_hardware_latency/pivot_2026-12-23/investor_H02_N1_round1.md` mục 3, điểm B2 và B5); (ii) môi trường dùng chung có
  nhiễu thật thì mức chậm nhỏ nhất bắt được chênh từ 2 lần trở lên (Drozdík 2023, kết luận, cùng chỗ; phép chia ở
  `protocol_evidence/pl_calc_stdout.txt#LIT-RATIO`; con số của Bulej 2020 là cho Java trên đám mây,
  `h02_cross_hardware_latency/pivot_2026-12-23/investor_evidence_N1/investor_producer_quotes_check_stdout.txt` dòng 14).
- Vì vậy thiết kế được định cỡ theo **ngưỡng có ý nghĩa thực tế nhỏ nhất 1,5 lần**, không theo δ kỳ vọng. Căn cứ của 1,5: sai số gấp
  1,5 lần tương đương phải đo gấp 2,25 lần số lượt để đạt cùng độ chính xác (`pl_calc_stdout.txt#SESOI`).
- **Cỡ mẫu**: mỗi máy 60 bộ ba A/A và 30 bộ ba tiêm 5% (`pl_calc_stdout.txt#N-PLAN`); sàn để phân tích một máy là 48 bộ ba A/A
  hợp lệ, và 6 buổi COMPLETE bảo đảm sàn đó (`#N-FLOOR`).
- **Xác suất của từng nhãn theo luật đã khoá, cho một máy** (mọi dòng giai đoạn B của `pl_size_sim_stdout.txt`; ID là nhãn trong
  ngoặc vuông ở đầu dòng; "bận ×2" = ba buổi có sai số gấp đôi ở cả hai cách bố trí):

| ID | Số bộ ba A/A | Sai số | Các buổi | ρ thật | Số máy giả | ADV | EQ | REV | INC |
|---|---|---|---|---|---|---|---|---|---|
| `B-00` | 60 | chuẩn | đều nhau | 1,00 | 20000 | 0,0156 | 0,6903 | 0,0152 | 0,2789 |
| `B-01` | 60 | chuẩn | 3 yên + 3 bận ×2 | 1,00 | 20000 | 0,0155 | 0,6190 | 0,0167 | 0,3488 |
| `B-02` | 60 | chuẩn | đều nhau | 1,50 | 20000 | 0,7486 | 0,0330 | 0,0000 | 0,2185 |
| `B-03` | 60 | chuẩn | 3 yên + 3 bận ×2 | 1,50 | 20000 | 0,7035 | 0,0325 | 0,0000 | 0,2640 |
| `B-04` | 60 | đuôi nặng (t4) | đều nhau | 1,00 | 20000 | 0,0162 | 0,3367 | 0,0162 | 0,6310 |
| `B-05` | 60 | đuôi nặng (t4) | 3 yên + 3 bận ×2 | 1,00 | 20000 | 0,0165 | 0,2775 | 0,0160 | 0,6900 |
| `B-06` | 60 | đuôi nặng (t4) | đều nhau | 1,50 | 20000 | 0,5423 | 0,0300 | 0,0000 | 0,4277 |
| `B-07` | 60 | đuôi nặng (t4) | 3 yên + 3 bận ×2 | 1,50 | 20000 | 0,5093 | 0,0317 | 0,0000 | 0,4590 |
| `B-08` | 48 | chuẩn | đều nhau | 1,00 | 20000 | 0,0154 | 0,5267 | 0,0163 | 0,4416 |
| `B-09` | 48 | chuẩn | 3 yên + 3 bận ×2 | 1,00 | 20000 | 0,0169 | 0,4459 | 0,0155 | 0,5217 |
| `B-10` | 48 | chuẩn | đều nhau | 1,50 | 20000 | 0,6431 | 0,0303 | 0,0000 | 0,3265 |
| `B-11` | 48 | chuẩn | 3 yên + 3 bận ×2 | 1,50 | 20000 | 0,5954 | 0,0324 | 0,0000 | 0,3722 |
| `B-12` | 48 | đuôi nặng (t4) | đều nhau | 1,00 | 20000 | 0,0164 | 0,1936 | 0,0165 | 0,7734 |
| `B-13` | 48 | đuôi nặng (t4) | 3 yên + 3 bận ×2 | 1,00 | 20000 | 0,0191 | 0,1523 | 0,0197 | 0,8090 |
| `B-14` | 48 | đuôi nặng (t4) | đều nhau | 1,50 | 20000 | 0,4493 | 0,0247 | 0,0000 | 0,5260 |
| `B-15` | 48 | đuôi nặng (t4) | 3 yên + 3 bận ×2 | 1,50 | 20000 | 0,4234 | 0,0222 | 0,0001 | 0,5544 |
| `B-16` | 60 | chuẩn | đều nhau | 2,00 | 5000 | 0,9968 | 0,0002 | 0,0000 | 0,0030 |
| `B-17` | 60 | đuôi nặng (t4) | đều nhau | 2,00 | 5000 | 0,9446 | 0,0002 | 0,0000 | 0,0552 |
| `B-18` | 48 | chuẩn | đều nhau | 2,00 | 5000 | 0,9840 | 0,0002 | 0,0000 | 0,0158 |
| `B-19` | 48 | đuôi nặng (t4) | đều nhau | 2,00 | 5000 | 0,8948 | 0,0004 | 0,0000 | 0,1048 |
| `B-20` | 60 | chuẩn | đều nhau | 1,25 | 5000 | 0,2726 | 0,2850 | 0,0002 | 0,4422 |
| `B-21` | 60 | chuẩn | đều nhau | 3,00 | 5000 | 1,0000 | 0,0000 | 0,0000 | 0,0000 |
| `B-22` | 60 | chuẩn | 3 buổi yên ρ = 1, 3 buổi bận SEQ gấp đôi DUET | 1,50 (gộp) | 5000 | 0,7146 | 0,0328 | 0,0000 | 0,2526 |
| `B-23` | 60 | chuẩn | đều nhau | 0,50 | 5000 | 0,0000 | 0,0000 | 0,9942 | 0,0058 |
| `B-24` | 60 | đuôi nặng (t4) | đều nhau | 1,25 | 5000 | 0,1836 | 0,1700 | 0,0008 | 0,6456 |
| `B-25` | 60 | đuôi nặng (t4) | đều nhau | 3,00 | 5000 | 0,9992 | 0,0000 | 0,0000 | 0,0008 |
| `B-26` | 60 | đuôi nặng (t4) | 3 buổi yên ρ = 1, 3 buổi bận SEQ gấp đôi DUET | 1,50 (gộp) | 5000 | 0,5156 | 0,0296 | 0,0000 | 0,4548 |
| `B-27` | 60 | đuôi nặng (t4) | đều nhau | 0,50 | 5000 | 0,0000 | 0,0000 | 0,9428 | 0,0572 |

- Đọc bảng, nói thẳng (các khoảng lấy ở `protocol_evidence/pl_size_summary_stdout.txt`):
  - `ρ` thật = 2,0: ADV với xác suất 0,9446 đến 0,9968 khi có 60 bộ ba (`#S-PWR20-60`), 0,8948 đến 0,9840 khi chỉ còn 48 (`#S-PWR20-48`).
  - `ρ` thật = 1,5: ADV với xác suất 0,5093 đến 0,7486 khi có 60 bộ ba (`#S-PWR15-ALL`). **Lực 0,80 tại 1,5 KHÔNG đạt.** Muốn đạt
    cần thêm buổi; tôi không thêm vì lệnh là làm xong nhanh. Xấp xỉ giải tích cho cùng câu hỏi: `pl_calc_stdout.txt#MAE-MDE-n60`.
  - `ρ` thật = 1,0: xếp đúng EQ với xác suất 0,6190 đến 0,6903 nếu sai số gần chuẩn, nhưng chỉ 0,2775 đến 0,3367 nếu đuôi nặng
    (`#S-EQ-NULL-60`); phần còn lại chủ yếu rơi vào INC. Tức là: nếu nhiễu của máy theo đợt, một kết quả "không kết luận được" là
    kết cục dễ gặp nhất ngay cả khi hai cách bố trí thật sự ngang nhau.
- **Kết quả phụ là tỉ lệ thì rộng**: tỉ lệ báo động giả trên 60 phép và tỉ lệ bắt được 5% trên 30 phép có khoảng Wilson ghi ở
  `pl_calc_stdout.txt#W-3-60`, `#W-15-30`, `#W-27-30`. Chúng được báo cáo kèm khoảng, không dùng để ra kết cục.
- **Mức tiêm 5% có nghĩa gì**: một phép so đơn lẻ thấy được 5% khi độ biến thiên giữa các lượt không quá khoảng 3,7%
  (`pl_calc_stdout.txt#CV-SEQ`, `#CV-DUET-k1.00`). Vai trò chính của cặp tiêm ở đây là kiểm độ đúng khi đáp án khác 0 (sai số trung
  bình trên 30 bộ ba, `#BIAS-30`), không phải đếm tỉ lệ bắt được.

### Kết quả phụ và cách tính khoảng của từng đại lượng (sửa điểm F3)

Mọi thứ ngoài `ρ` của Mac là mô tả: không dùng để ra kết cục, ghi rõ là thăm dò. Cách tính khoảng khoá như sau.

| Đại lượng | Khoảng | Ghi chú |
|---|---|---|
| `ρ` SEQ/DUET của Mac (chính) | bootstrap ở mục trên; mức 97,5% cho ADV/REV, 94% cho EQ | mức sai lầm đã mô phỏng |
| `ρ` SEQ/DUET của Y545 (mở rộng) | cùng luật, cùng hai mức | nhãn thăm dò, ngoài họ chính |
| `ρ` RMIT/DUET, `ρ` SEQ/RMIT; tỉ số RMSE (S5); `ρ` theo nhãn YÊN / CÓ NGƯỜI / NỀN BẬN; `ρ` theo tải | cùng 10 000 lần lặp bootstrap đó (cùng hạt giống, cùng các bộ ba được rút; với nhóm con thì rút trong các bộ ba của nhóm ở từng buổi), phân vị 2,5 và 97,5 | mức phủ thật của các khoảng này CHƯA được mô phỏng; bản thảo phải ghi "khoảng bootstrap 95% danh nghĩa" |
| `κ` của DUET và `κ` của các khối RMIT | như dòng trên: cùng 10 000 lần lặp, phân vị 2,5 và 97,5 của `κ*` | như dòng trên; nhãn của `κ` dưới đây vì thế là nhãn mô tả |
| Tỉ lệ báo động giả, độ phủ, tỉ lệ bắt được 5% | Wilson 95% | — |
| Sai số trung bình trên cặp tiêm (chung và theo tải) | khoảng t 95%, `ddof = 1`, bậc tự do số bộ ba trừ 1 | — |
| Mức chậm nhỏ nhất thấy được (trung vị của `exp(t · SE) − 1`), thời gian đồng hồ mỗi phép so | không có khoảng; báo trung vị và tứ phân vị | — |
| Tương quan hạng giữa `|e|` và `1 − cpu_frac`; theo vị trí trong cặp DUET | không có khoảng; báo hệ số và số quan sát | — |

- `κ = Σ_c s²_d,c / Σ_c (s²_x,c + s²_y,c)` trên các bộ ba A/A, cách DUET (mọi `s²` dùng `ddof = 1` trên 10 cặp của phép so). κ = 1:
  ghép cặp không triệt được gì; κ < 1: nhiễu chung bị triệt; κ > 1: hai bên giành nhau. Đây là số trả lời RQ2. Nhãn mô tả: "triệt"
  nếu cận trên của khoảng dưới 1; "giành nhau" nếu cận dưới trên 1; còn lại "không thấy bằng chứng triệt". Vì mức sai lầm của nhãn
  này chưa được mô phỏng, bản thảo phải in `κ` kèm khoảng và ghi rõ nhãn là mô tả.
- Tỉ lệ báo động giả = số phép A/A có khoảng 95% không chứa 0 chia số phép A/A; độ phủ = số phép (A/A và tiêm) có khoảng 95% chứa
  đáp án chia tổng số phép; tỉ lệ bắt được = số phép tiêm có cận dưới khoảng 95% trên 0 chia số phép tiêm.
- Chẩn đoán ở quyền người dùng: `cpu_frac = cpu_ns / wall_ns` của từng lượt.
- **Phân tích độ nhạy định trước**: S1 RMIT tính theo cặp trong khối; S2 DUET lấy 10 cặp đầu bất kể độ lệch lúc bắt đầu; S3 bỏ buổi
  có cờ `state_changed`; S4 bỏ lần lượt từng buổi; S5 RMSE thay MAE; S6 gộp sai số của A/A và cặp tiêm. Ghi nhận G1 của reviewer:
  luật V3 chỉ lọc cách DUET, nên kết cục chính phải được đọc cùng S2 và cùng số cặp bị thay theo từng nhãn tình trạng máy.

### Điều kiện bác bỏ H0 và bài báo là gì ở từng kết cục

Nhãn của một máy (xét theo đúng thứ tự này):

| Nhãn | Điều kiện bằng số |
|---|---|
| **KHÔNG ĐỦ DỮ LIỆU** | dưới 48 bộ ba A/A hợp lệ khi máy đã dừng (kể cả khi máy bị loại giữa chừng) |
| **EQ** "ngang nhau trong phạm vi 1,5 lần" | khoảng 94% của `ρ` nằm trọn trong (1/1,5 ; 1,5) |
| **ADV** "cặp đồng bộ sai ít hơn" | không EQ, và cận dưới của khoảng 97,5% lớn hơn 1 |
| **REV** "cặp đồng bộ sai nhiều hơn" | không EQ, và cận trên của khoảng 97,5% nhỏ hơn 1 |
| **INC** "không kết luận được" | còn lại |

Kết cục của nghiên cứu do **nhãn của Mac** quyết định, một mình:

| Kết cục | Điều kiện | Bài báo là gì (một máy) | Đề nghị của tôi, viết trước |
|---|---|---|---|
| R-A | Mac: ADV | trên một máy Apple M3 Pro dùng hằng ngày, cặp đồng bộ cho sai số A/A nhỏ hơn đo lần lượt; kèm cỡ, khoảng, `κ`, số bộ ba theo tình trạng máy | viết bài |
| R-B | Mac: REV | trên máy nhân lai không ghim được nhân này, giả định "nhiễu đánh đều hai bên" không đứng; kèm `κ` | viết bài |
| R-C | Mac: EQ | bài xác nhận trên một máy: đo lần lượt liền nhau không kém hơn 1,5 lần; hai nguồn đã dự đoán điều này cho máy yên; độ mới thấp | viết nếu investor xác nhận tạp chí đã khoá còn hợp |
| R-D | Mac: INC hoặc KHÔNG ĐỦ DỮ LIỆU, hoặc Mac bị loại trước khi có buổi tính | không có kết luận nào đủ chắc | đề nghị DỪNG, không viết bài; không xin thêm buổi ngoài trần |

- **Một máy đỡ được gì, và không đỡ được gì.** Đỡ được: một câu về chiếc máy này, hệ điều hành này, năm tải này, trong các ngày
  đã đo, với mức sai lầm ở trên. Không đỡ được: "trên laptop", "trên máy cá nhân", bất kỳ câu nào về Windows, về CPU Intel, hay về
  vế (b) của RQ2. Tiêu đề, tóm tắt và kết luận của bản thảo phải nêu "một máy". Ở vòng 1 tôi viết rằng tôi không khẳng định một
  máy đủ cho một bài ở tạp chí đã khoá; điều đó không đổi. Lệnh của anh là làm cho xong trên máy làm được; tạp chí có nhận một
  nghiên cứu một máy hay không là việc investor xét ở bước sau và không phải điều file này chứng minh.
- **Nếu phần mở rộng Y545 chạy**: nhãn của Y545 được báo cáo trong một mục riêng ("máy thứ hai, thăm dò"), kèm câu về xác suất
  báo nhầm khi có hai máy (`#S-FD-TWO`). Nó không đổi kết cục R-A đến R-D. Nếu hai máy cùng nhãn, bản thảo được viết "cùng nhãn
  trên máy thứ hai (thăm dò)"; nếu khác nhãn thì viết đúng là khác.
- Ở mọi kết cục, dữ liệu đi qua reviewer (cổng bằng chứng) rồi investor (tạp chí còn hợp không). Bảng này cố định kết cục LÀ gì.

## P2. Danh sách script (tổng số: 10)

Worker viết theo đặc tả ở Phụ lục C. Bảy file đo chỉ dùng thư viện chuẩn Python (từ 3.10). Producer không viết và không chạy file nào.

| Script | Việc làm | Phụ thuộc | Input | Output |
|---|---|---|---|---|
| `scripts/h02n1_lib.py` | thư viện chung: đồng hồ, nguồn điện, đọc tải, ghim nhân, giữ thức, lịch ngẫu nhiên, ước lượng, các hàm cổng (ngưỡng), ghi file LF, mã băm | — | — | — |
| `scripts/h02n1_child.py` | một lượt: 5 tải và tải đối chứng `sleep_ctl`, giao thức READY/GO, in một dòng JSON | lib | tham số dòng lệnh | stdout |
| `scripts/00_selftest.py` | tự kiểm logic, không đo: ước lượng trên số cho sẵn, phân vị t, lịch, hạt giống, phân loại nhãn, các hàm cổng tại biên ngưỡng, đổi đơn vị, file LF | lib | — | `SELFTEST OK` |
| `scripts/01_state_check.py` | đọc trạng thái máy, không đổi gì | lib | — | `raw/state_<máy>_<UTC>/` |
| `scripts/02_instrument_check.py` | kiểm dụng cụ IC1-IC14, hiệu chuẩn số vòng lặp | lib, child, `GO.json` | — | `raw/ic_<máy>_<UTC>/` có `calibration.json` |
| `scripts/03_session.py` | một buổi tính: pre-flight, 15 bộ ba, đồng hồ canh, đóng gói | lib, child, `calibration.json`, `GO.json`, `SCRIPTS_SHA256.txt` | — | `raw/sess_<máy>_<kk>_<UTC>/` |
| `scripts/04_verify_raw.py` | kiểm mã băm, LF, lược đồ, sổ buổi; đếm bộ ba hợp lệ; KHÔNG tính sai số; cờ `--scripts`, `--go`, `--ic` cho pre-flight; cờ `--recover` đóng gói buổi bị ngắt; cờ `--committed <thư mục>` đếm file của một thư mục thô đã vào git (Phụ lục A) | lib | `raw/`, thư mục tạm | báo cáo PASS/FAIL |
| `03_derived/compute_metrics.py` | tính mọi số ở P1 từ `raw/`; chỉ chạy khi luật dừng đã đạt | lib | `raw/` | `03_derived/metrics.json` |
| `03_derived/tables/build_tables.py` | sinh bảng | — | `metrics.json` | `tab_01..03_*.tex` |
| `03_derived/figures/generate_figures.py` | vẽ hình từ `raw/` và `metrics.json` (cần matplotlib trong venv của đề tài, không cài trên Y545) | — | `raw/`, `metrics.json` | `fig_01..03_*.png` |

Sơ đồ phụ thuộc (DAG):
`00_selftest → 01_state_check → 02_instrument_check → [reviewer xét bằng chứng IC] → 03_session (6 đến 8 lần mỗi máy) → 04_verify_raw → compute_metrics → build_tables, generate_figures`

Hai file không phải script nhưng là đầu vào bị khoá: `scripts/SCRIPTS_SHA256.txt` (mã băm bảy file đo, do worker sinh khi nộp
script) và `02_experiments/GO.json`. `GO.json` do research-worker ghi, hai lần: trước lượt IC, mục `ic` mang mã `NO-QUESTIONS-1`;
sau khi reviewer ra phán quyết CHẤP THUẬN về bằng chứng của lượt IC, worker ghi thêm mục `sessions` mang mã đó, `ic_folder` (tên
thư mục `ic_` đã được xét), `ic_review` (đường dẫn file phán quyết dưới `06_reviews/`) và `ic_review_sha256`. Không agent nào khác
ghi file này; reviewer không ghi nó. `02` và `03` từ chối chạy trên Mac khi thiếu mục tương ứng (điều kiện GO và thứ lệnh `--go`
kiểm: P6). Với Y545 không cần
mục nào: việc một người tự gõ lệnh ở máy đó là sự cho phép. Phiên bản matplotlib được ghim kèm mã băm trong
`03_derived/requirements.txt` trước hình đầu tiên (ghi nhận G11).

## P3. Thời gian từng script

| Script | Dự kiến (phút) | Căn cứ ước lượng | Hard timeout (phút) | Chạy nền + checkpoint (bắt buộc nếu > 5 phút) |
|---|---|---|---|---|
| `00_selftest.py` | dưới 1 | không đo, chỉ tính | 3 | không cần |
| `01_state_check.py` | dưới 1 | khoảng 10 lệnh đọc | 3 | không cần |
| `02_instrument_check.py` | 8,0 | `pl_calc_stdout.txt#T-IC` (đầu vào là GIẢ ĐỊNH, chưa đo) | đồng hồ canh 19, chiếm máy tối đa 20 (`#T-IC`) | worker chạy nền; ghi kết quả từng mục IC ngay khi xong |
| `03_session.py` | 40,4 | `#T-SESS` (GIẢ ĐỊNH; IC11 kiểm lại bằng số đo) | đồng hồ canh 68, chiếm máy tối đa 70 (`#T-WATCH`) | worker chạy nền; checkpoint sau mỗi bộ ba (ghi thêm rồi fsync); không chạy tiếp buổi dở |
| `04_verify_raw.py` | dưới 1 | đọc vài MB | 5 | không cần |
| `compute_metrics.py` | dưới 5 | bootstrap 10 000 lần trên tối đa 90 bộ ba mỗi máy | 15 | chạy nền nếu vượt 5 phút; tất định, chạy lại được |
| `build_tables.py` | dưới 1 | — | 3 | không cần |
| `generate_figures.py` | dưới 2 | — | 5 | không cần |

Tổng giờ máy dự kiến, đường chính (một máy): 4,17 giờ (`#H-PLAN-1`). Trần giờ máy, một máy: 10,33 giờ (`#H-CAP-1`). Nếu phần mở
rộng cũng chạy: dự kiến 8,34 giờ, trần 20,67 giờ, đúng bằng con số đã ghi ở mục H02N1-PROTOCOL-1 (`#H-PLAN-2`, `#H-CAP-2`).
Số lượt agent khởi chạy trên Mac: `#RUNS-1`. So với các kế hoạch trước: `#OLD-PLAN`.

## P4. Điều gì làm kết quả đo VỨT ĐI

Nguyên tắc: một bộ ba bị huỷ thì huỷ cả ba cách bố trí của nó, ghi lý do, không chạy lại trong buổi. **Tải nền, nhiệt, tiến trình
lạ, người đang dùng máy, lượt chạy lâu (dưới timeout), độ phủ thời gian thấp của một cặp KHÔNG phải lý do huỷ**: huỷ theo các dấu
hiệu đó là lọc theo chính kết quả và sẽ làm đẹp số liệu.

| Script | Nguyên nhân | Dấu hiệu phát hiện (lệnh, ngưỡng) | Xử lý |
|---|---|---|---|
| 03 | V1 rút sạc | đọc nguồn 4 lần mỗi bộ ba: đầu, sau mỗi cách bố trí trong hai cách đầu, cuối (Mac: `pmset -g batt` có `AC Power`; Y545: `GetSystemPowerStatus`, `ACLineStatus = 1`); một lần đọc không phải AC. Rút rồi cắm lại gọn giữa hai lần đọc (tối đa khoảng 58 giây, `#POWER-READS`) thì KHÔNG thấy được | huỷ bộ ba đó; buổi kết thúc ngay, PARTIAL lý do POWER |
| 03 | V2 lượt hỏng | một trong 60 lượt của bộ ba: mã thoát khác 0, không có dòng kết quả trong 20 giây (`#V-TIMEOUT`), hoặc mã kiểm công việc khác mã tham chiếu trong `calibration.json` | huỷ bộ ba; buổi chạy tiếp |
| 03 | V3 cặp không bắt đầu cùng lúc | độ lệch lúc bắt đầu của hai bên trên 40 ms (`#IC-SKEW`); cặp lệch được ghi lại rồi chạy cặp khác, tối đa 3 cặp thêm cho một phép so; không đủ 10 cặp đạt | huỷ bộ ba; số cặp lệch được báo cáo theo máy và nhãn tình trạng; S2 phân tích lại không lọc |
| 03 | V4 máy ngủ giữa một bộ ba | hiệu giữa hai bộ đếm, một có đếm lúc ngủ và một không đếm, tính từ đầu tới cuối bộ ba, vượt 0,1 giây (`#V4-THR`). Mac: `CLOCK_MONOTONIC_RAW` trừ `CLOCK_UPTIME_RAW`. Y545: `QueryPerformanceCounter` trừ `QueryUnbiasedInterruptTime`. Chi tiết và giới hạn: ngay dưới bảng | huỷ bộ ba; buổi chạy tiếp |
| 03 | V5 ghim nhân không ăn (chỉ Y545) | mặt nạ đọc lại bằng `GetProcessAffinityMask` khác mặt nạ đã đặt, ở bất kỳ lượt nào | huỷ bộ ba; buổi chạy tiếp |
| 03 | V6 script bị đổi trong buổi | mã băm bảy file đo ở cuối buổi khác ở đầu buổi, hoặc khác `SCRIPTS_SHA256.txt` | cả buổi INTEGRITY-VOID: không bộ ba nào được dùng |
| 03 | V7 buổi chạm đồng hồ canh | trước mỗi lần khởi chạy một lượt và trong lúc chờ kết quả, tiến trình cha so thời gian đã trôi (bộ đếm có đếm lúc ngủ) với 68 phút | dừng các tiến trình con của chính nó; bộ ba đang dở bị huỷ lý do TIME; không bộ ba mới; đóng gói bình thường; buổi là PARTIAL lý do TIME (P6) |
| 03, 04 | hỏng file, CRLF | `04_verify_raw.py`: mã băm lệch, có byte CR trong file văn bản, thiếu file, sai lược đồ | buổi INTEGRITY-VOID |
| 03 | hai phép đo cùng lúc trên một máy | file khoá trong thư mục tạm còn PID sống | REFUSED loại "điều kiện": không đo gì |
| 03, 04 | buổi bị ngắt đột ngột (tiến trình bị dừng, cửa sổ bị đóng, máy tắt) | thư mục tạm có buổi chưa có dấu `FINALIZED` mà PID trong file khoá đã chết | `04_verify_raw.py --recover` (được `02` và `03` tự gọi khi bắt đầu, và worker gọi được riêng) đóng gói buổi đó thành PARTIAL lý do INTERRUPTED (P6) |
| 02 | dụng cụ không đạt | bất kỳ mục IC1-IC14 nào FAIL (P6) | không buổi nào được tính trên máy đó cho tới khi IC đạt; tối đa 3 lượt IC được đếm mỗi máy |
| compute | xem dữ liệu trước khi xong | `compute_metrics.py` từ chối chạy khi sổ buổi chưa đạt luật dừng | không có phân tích giữa chừng |

**Luật V4, nói cho đúng thứ nó làm được (sửa điểm F2 b).** Luật vòng 1 so `time.time_ns` với `perf_counter_ns` và không thể nổ trên
Windows, vì bộ đếm hiệu năng của Windows vẫn chạy khi máy ngủ (câu của Microsoft do reviewer tải và trích:
`06_reviews/review_protocol_round1.md` mục 4, F2 b). Luật mới so hai bộ đếm mà tài liệu của hệ điều hành nói là khác nhau đúng ở chỗ đó:
- Mac: trang `man clock_gettime` của macOS 15.7 trên máy này, chép vào `protocol_evidence/mac_round2_docs_stdout.txt`:
  `CLOCK_MONOTONIC` "will continue to increment while the system is asleep"; `CLOCK_MONOTONIC_RAW` tăng "like CLOCK_MONOTONIC";
  `CLOCK_UPTIME_RAW` tăng "in the same manner as CLOCK_MONOTONIC_RAW, but that does not increment while the system is asleep". Việc
  `CLOCK_MONOTONIC_RAW` có đếm lúc ngủ là suy ra từ hai câu đó, không phải một câu nói thẳng. Hai hằng số này có trong mô-đun
  `time` của Python trên máy này (cùng file).
- Y545: Microsoft Learn, trang `QueryUnbiasedInterruptTime` (`protocol_evidence/win_clock_docs_log.txt`, câu Q1): "The unbiased
  interrupt-time count does not include time the system spends in sleep or hibernation."
- **Không kiểm được bằng thực nghiệm**: không lượt IC nào cho máy ngủ thật (làm vậy là đổi trạng thái máy và cần người đánh thức).
  Vì thế khả năng nổ của V4 đứng trên tài liệu, không trên một lần thử. Thứ kiểm được: IC1 đọc hai bộ đếm và đòi hiệu của chúng
  sau 1 giây chờ không quá 0,1 giây (không báo nhầm khi máy thức); `00_selftest.py` thử hàm so sánh tại biên 0,1 giây bằng số cho sẵn.
- **Hệ quả nếu V4 vẫn sót một giấc ngủ**: trên Mac, đồng hồ bấm giờ của lượt (`perf_counter` = `mach_absolute_time`, theo
  `get_clock_info` trên máy này) không đếm lúc ngủ, nên thời gian ngủ không cộng vào `T`; thứ còn lại là giai đoạn máy vừa thức
  dậy, và nó là nhiễu như mọi nhiễu khác. Trên Y545 đồng hồ bấm giờ có đếm lúc ngủ, nên một giấc ngủ lọt lưới sẽ kéo dài `T` của
  lượt đang chạy tới tối đa 20 giây (quá thì V2 nổ); đây là rủi ro còn lại của phần mở rộng và phải được ghi trong bài nếu Y545 chạy.
- "Máy treo" không còn nằm trong V4: một lần treo ngắn hơn timeout không phân biệt được với nhiễu và được coi là nhiễu; dài hơn
  thì V2 hoặc V7 bắt.

**Lỗi đơn vị, nói cho đúng (sửa điểm F2 a).** Câu vòng 1 "cặp đối chứng +50% sẽ lộ lỗi đơn vị" là sai và đã bị rút.
- Sai số `e` và tỉ số `ρ` KHÔNG đổi khi cả hai bên bị đọc sai cùng một hệ số; chúng không cần được bảo vệ khỏi lỗi đó. IC10 lộ được
  đổi nhầm hai bên, mất phần việc tiêm, và lỗi chỉ ở một bên; không lộ được lỗi đơn vị chung (`pl_calc_stdout.txt#IC-CTL-BUG`).
- Thứ bị lỗi đơn vị làm hỏng là các cổng dùng thời gian tuyệt đối. Mỗi cổng có một phép kiểm nổ được thật:
  - thời lượng một lượt (cửa sổ hiệu chuẩn IC4): **IC13**, đối chứng thời lượng biết trước. Tải `sleep_ctl` ngủ đúng 1,000 giây
    trong vùng bấm giờ; thời lượng báo về phải từ 0,99 đến 1,25 giây ở 3/3 lượt (`#IC-DUR`);
  - độ lệch lúc bắt đầu (IC8, V3): **IC14**, đối chứng độ lệch biết trước. Ở 5 cặp, lệnh GO thứ hai bị cố ý chậm 0,200 giây; độ
    lệch đo được phải từ 0,18 đến 0,40 giây ở 5/5 cặp và cả 5 cặp phải bị luật 40 ms loại (`#IC-SKEWCTL`);
  - timeout 20 giây của lượt (V2): được truyền thẳng, tính bằng giây, cho tham số timeout của thư viện chuẩn Python; selftest
    khẳng định hằng số bằng 20;
  - 0,1 giây của V4 và 68 phút của V7: mọi số đọc đồng hồ là nano giây nguyên và chỉ đổi sang giây qua một hàm duy nhất trong
    `h02n1_lib.py`; selftest thử hàm đó và thử từng hàm cổng ngay dưới và ngay trên ngưỡng (ví dụ 99 999 999 ns đạt, 100 000 001 ns
    không đạt). IC11 thêm cận dưới: bộ ba A/A của IC10 phải mất ít nhất 30 giây (`#IC-TMIN`), nên một đồng hồ phiên đọc nhỏ đi
    1000 lần cũng lộ.
- Còn lại, không phát hiện được: một lỗi đơn vị trong chính số đọc tải ở mục 0.5 (không ngưỡng huỷ nào dùng chúng; chúng chỉ để mô tả).

Các mục bắt buộc phải xét:

- **Cache chưa ổn định**: mỗi lượt làm nóng 25% số vòng; IC6 kiểm khối con đầu so với phần còn lại, ngưỡng [0,80 ; 1,20]; ở ngưỡng
  đó độ lệch của đáp án cặp tiêm dưới 1% của hiệu ứng (`#IC-WARM-0.20`). Trong buổi tính không phải lý do huỷ.
- **Turbo boost / quá nhiệt**: không khống chế, không huỷ; là đối tượng nghiên cứu. Mac: `pmset -g therm` được ghi ở đầu và cuối
  buổi. Y545: chỉ số tăng tốc CPU được ghi.
- **Hết RAM gây swap**: tải của ta nhỏ (IC7: đỉnh bộ nhớ mỗi tiến trình con không quá 256 MiB, `#IC-MEM`). Swap do ứng dụng khác gây
  ra là nhiễu thật, không huỷ.
- **Tiến trình khác chen vào**: không huỷ (đối tượng nghiên cứu). Riêng một phép đo thứ hai của chính đề tài thì bị chặn bằng file khoá.
- **Rò rỉ dữ liệu giữa fold hoặc theo thời gian**: không có học máy, không có fold. Điều tương đương ở đây: dữ liệu của kiểm dụng
  cụ không bao giờ vào phân tích (cờ `counted = false`, thư mục `ic_`), và không có lần xem kết quả giữa chừng.
- **`ddof=0` lẫn `ddof=1`**: phương sai bên trong một phép so dùng `ddof = 1`; MAE và RMSE chia cho n vì đáp án đã biết; mỗi mục
  của `metrics.json` ghi trường `ddof`; `00_selftest.py` kiểm bằng số cho sẵn.
- **Seed trùng**: hạt giống của buổi = 8 byte đầu của SHA-256 chuỗi `h02n1|<máy>|<số thứ tự buổi>`; selftest kiểm 16 hạt giống
  khác nhau và lịch tái tạo được; hạt giống bootstrap cố định 20261224.
- **Sai đơn vị (ms / µs)**: xem đoạn "Lỗi đơn vị" ngay trên.

## P5. Pre-flight — phải đạt hết mới được chạy

`03_session.py` tự chạy cả bảng này và in từng dòng; một dòng không đạt là REFUSED, không đo gì. Mọi lệnh dưới đây dán được nguyên
văn từ gốc repo. Trên Y545 thay `python3` bằng `python`.

| Điều kiện | Lệnh kiểm | Kết quả phải thấy |
|---|---|---|
| Cây git sạch ở phần script | `git status --short -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts research_projects/h02n1_paired_benchmarking_laptops/03_derived` | rỗng |
| Bộ script đúng bản đã khoá | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --scripts` | `SCRIPTS OK 7/7` |
| Không dính cách đo cũ | `grep -rn "h02_cross_hardware_latency" research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts research_projects/h02n1_paired_benchmarking_laptops/03_derived` | không dòng nào |
| Quy tắc xuống dòng đã đặt trước file thô đầu tiên | `git check-attr text -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/x` | dòng in ra kết thúc bằng `text: unset` |
| File số đo không bị luật ignore của repo chặn | `git check-ignore research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/x/trials.jsonl` | không dòng nào, mã thoát 1 (file `02_experiments/.gitignore` của đề tài đã có dòng `!raw/**/*.jsonl`, Phụ lục B; thiếu file đó thì lệnh in lại đường dẫn trên, mã thoát 0) |
| Được phép chạy trên máy này | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --go` | Mac: `GO OK mac NO-QUESTIONS-1 review=<file của reviewer> result=CHẤP THUẬN ic=<thư mục ic_>`; Y545: `GO OK y545 started-by-a-person` |
| Kiểm dụng cụ đã đạt trên máy này | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --ic` | `IC PASS 14/14 <thư mục ic_>` |
| CPU governor / GPU rảnh | KHÔNG khống chế (không đổi thiết lập); `01_state_check.py` ghi lại: Mac `lowpowermode`; Y545 gói điện và chỉ số tăng tốc. GPU không dùng | dòng `STATE CHECK ... class=` được in và lưu |
| Đang cắm sạc | tự kiểm (V1) | `power: AC` |
| Ổ đĩa trống ≥ 1 GB (`pl_calc_stdout.txt#DISK`) | `python3 -c "import shutil;print(shutil.disk_usage('.').free//2**30)"` | số ≥ 1 |
| Phiên bản thư viện đã khoá | không có thư viện ngoài trong bảy file đo; `python3 --version` | đúng phiên bản ghi trong `calibration.json` |
| Hash dữ liệu đầu vào | đầu vào là dữ liệu do tải tự sinh từ hằng số; kiểm bằng mã kiểm công việc tham chiếu và mã băm `calibration.json` | `CALIBRATION OK` |
| Không quá 2 buổi một ngày, cách lúc buổi trước kết thúc ít nhất 60 phút; chưa quá trần 8 buổi và 21 ngày | tự kiểm theo sổ buổi | `ledger: session k of at most 8 (target 6 COMPLETE)` |
| Smoke test | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/03_session.py --smoke_test --n 1` | exit 0, dòng cuối `SMOKE OK` (một bộ ba với R = 2, không tính) |
| Không có phép đo khác trên máy; không còn buổi bị ngắt chưa đóng gói | file khoá trong thư mục tạm; `--recover` đã chạy | `lock: free`, `recover: nothing pending` hoặc `recover: packaged <tên>` |
| Máy không ngủ giữa buổi | tự xin giữ thức ở mức tiến trình (Mac: chạy dưới `caffeinate -i`; Y545: `SetThreadExecutionState`); không đổi thiết lập nào | `awake: held` |
| Hai bộ đếm của luật V4 đọc được | tự kiểm | `sleep clocks: ok` |

## P6. Ngưỡng quyết định và luật dừng (khoá trước khi có dữ liệu)

### Kiểm dụng cụ (IC): 14 mục, phải đạt 14/14 trên từng máy

| Mục | Kiểm gì | Ngưỡng đạt | Căn cứ |
|---|---|---|---|
| IC1 | môi trường | Python ≥ 3.10, 64-bit; mã băm 7/7 file khớp; đọc được nguồn điện và là AC; giữ thức được; thư mục tạm ghi được; hai bộ đếm của V4 đọc được và hiệu của chúng sau 1 giây chờ ≤ 0,1 giây | điều kiện để các mục sau có nghĩa; `#V4-THR` |
| IC2 | đồng hồ | `perf_counter` đơn điệu, độ phân giải ≤ 1e-6 giây | `#IC-RES` |
| IC3 | đồng hồ dùng chung giữa hai tiến trình | 20/20 lần hỏi-đáp: số đọc của tiến trình con nằm giữa hai số đọc của tiến trình cha. Thử `perf_counter_ns`; không được thì `time.time_ns` với điều kiện độ phân giải do `get_clock_info('time')` báo ≤ 0,001 giây; cả hai không được là FAIL | cần để đo độ lệch lúc bắt đầu; ghi nhận G8: `perf_counter` dùng chung giữa các tiến trình trên Windows từ Python 3.10 (câu docs.python.org do reviewer tải: `06_reviews/checks/protocol_round1/revp1_clock_docs_stdout.txt`) |
| IC4 | hiệu chuẩn | với mỗi tải: `N_A` là bội của 20 và ≥ 100; trung vị thời gian có bấm giờ của 3 lượt nằm trong [1,60 ; 2,50] giây | `#IC-CAL` |
| IC5 | công việc tất định | mã kiểm công việc giống nhau ở 3/3 lượt của từng tải (15/15) | là cơ sở của "đáp án biết trước" |
| IC6 | đã nóng máy | với mỗi tải: tỉ số (khối con đầu chia trung vị 19 khối còn lại), lấy trung vị trên 3 lượt hiệu chuẩn, nằm trong [0,80 ; 1,20] | `#IC-WARM-0.20` |
| IC7 | bộ nhớ | đỉnh bộ nhớ của tiến trình con ≤ 256 MiB ở 15/15 lượt | `#IC-MEM` |
| IC8 | cặp bắt đầu cùng lúc | ít nhất 19 trên 20 cặp có độ lệch ≤ 40 ms | `#IC-SKEW`, `#IC-SYNC-p0.99` đến `#IC-SYNC-p0.80` |
| IC9 | ghim nhân (Y545) | mặt nạ đọc lại đúng ở 40/40 tiến trình con của IC8. Mac: in `N/A (no pinning on this OS)`, tính là đạt | Mac không ghim được: `h02_cross_hardware_latency/pivot_2026-12-23/evidence/N1_revised_log.txt` PART 5 (chỉ tóm tắt tìm kiếm, UNVERIFIED) |
| IC10 | đối chứng có đáp án | một bộ ba A/A: cả 3 ước lượng tỉ số trong [0,80 ; 1,25]; một bộ ba +50%: cả 3 ước lượng trong [1,25 ; 1,80]. Mục này chứng minh dấu và cỡ thô, không chứng minh độ đúng ở mức 5% | `#IC-CTL-cv0.010` đến `#IC-CTL-cv0.234`, `#IC-CTL-WINDOW`, `#IC-CTL-BUG` |
| IC11 | thời gian | bộ ba A/A của IC10 mất từ 30 đến 240 giây; cả lượt IC không chạm đồng hồ canh 19 phút | `#T-HARD`, `#IC-TMIN`, `#T-IC` |
| IC12 | đường dữ liệu | đóng gói xong: mã băm khớp 100% số file, 0 byte CR, `04_verify_raw.py` PASS trên thư mục `ic_` | luật LF của `RESEARCH_EXPERIENCE.md` (g-05, g-07) |
| IC13 | thời lượng biết trước | tải `sleep_ctl` (ngủ 1,000 giây trong vùng bấm giờ): thời lượng báo về trong [0,99 ; 1,25] giây ở 3/3 lượt | `#IC-DUR` |
| IC14 | độ lệch biết trước | 5 cặp có lệnh GO thứ hai chậm 0,200 giây: độ lệch đo được trong [0,18 ; 0,40] giây ở 5/5 cặp, và cả 5 bị luật 40 ms loại | `#IC-SKEWCTL` |

IC không tính ra `ρ`, MAE hay κ và không ai xem các số đó trên dữ liệu IC; nó chỉ có một bộ ba A/A. Vì vậy IC không phải pilot đo
hiệu ứng.

**Đếm lượt IC.** Một lượt IC chỉ được ĐẾM (vào trần 3 lượt mỗi máy) khi nó đã chạy tới IC2. Lượt dừng ở IC1 vì một điều kiện bên
ngoài (chưa cắm sạc, thiếu mục `GO.json`, file khoá đang bị giữ) là `IC NOT STARTED`, không đếm, chạy lại khi điều kiện hết. Sau một
lượt được đếm mà FAIL: nếu các mục trượt đều thuộc nhóm nhạy với tải của máy (IC8, IC10, IC11, IC13, IC14) thì được chạy lại một
lượt nữa mà không cần sửa mã; nếu có mục khác trượt thì phải có bản bổ sung sửa mã được reviewer duyệt rồi mới chạy lại. Trần vẫn
là 3 lượt được đếm.

### GO / NO-GO / dừng

- **GO cho các buổi tính trên Mac**, phải đủ cả bốn điều: (1) IC đạt 14/14 trên Mac; (2) reviewer đã ra phán quyết **CHẤP THUẬN**
  (APPROVE) về bằng chứng của đúng lượt IC đó. Phán quyết TRẢ VỀ hay BÁC BỎ thì KHÔNG buổi nào được chạy: bằng chứng được sửa và
  xét lại trong trần 3 vòng của cổng bằng chứng; (3) research-worker, sau khi orchestrator chuyển phán quyết đó, đã ghi `GO.json`
  như ở P2; (4) phê duyệt chạy đã có trong NO-QUESTIONS-1. Không chờ thêm câu trả lời nào.
- **Lệnh `--go` kiểm gì ở file phán quyết được dẫn** (trên Mac; một mục không đạt là REFUSED loại "điều kiện"): file `ic_review`
  nằm dưới `06_reviews/` của đề tài, tồn tại và đã được git theo dõi; SHA-256 của nó bằng `ic_review_sha256`; trong file có một
  dòng bắt đầu bằng `Kết quả: CHẤP THUẬN` (dòng của khối "Hồ sơ quyết định", `RESEARCH_GOVERNANCE.md` mục 5); trong file có tên
  thư mục `ic_folder`, và đó đúng là thư mục mà cờ `--ic` báo PASS 14/14. Lệnh này chỉ chặn việc bấm chạy sớm; nó không thay việc
  reviewer xét.
- **NO-GO cho một máy**: đủ 3 lượt IC được đếm mà chưa đạt. Máy bị loại. Nếu đó là Mac: dừng kỹ thuật, kết cục R-D, orchestrator
  ghi lại để anh biết (không phải câu hỏi). Nếu đó là Y545: phần mở rộng không có, không gì khác đổi.
- **Sổ buổi và số thứ tự.** Mỗi lần `03_session.py` qua được pre-flight, nó ghi NGAY một dòng `STARTED` vào sổ buổi với số thứ tự
  k kế tiếp (1, 2, ...), rồi mới đo; khi kết thúc ghi thêm một dòng trạng thái. Số thứ tự không bao giờ dùng lại. Hạt giống của
  buổi suy từ k. Buổi chạy bù không có vị trí riêng: nó chỉ là buổi mang số thứ tự kế tiếp, chạy theo đúng luật nhịp. Dòng mở đầu
  in `Session k of at most 8 on <máy> (COMPLETE so far: c of 6)`.
- **Trạng thái của một buổi**:
  - COMPLETE: đủ 15 bộ ba đã chạy, ít nhất 12 hợp lệ trong đó ít nhất 8 là A/A (`#N-FLOOR`), mã băm script không đổi.
  - PARTIAL: kết thúc sớm vì rút sạc (POWER), chạm đồng hồ canh (TIME), bị ngắt (INTERRUPTED), hoặc chạy đủ nhưng không đạt số bộ
    ba hợp lệ của COMPLETE (YIELD). Các bộ ba hợp lệ của nó VẪN được dùng. Thư mục được ghi vào `raw/` kèm lý do.
  - INTEGRITY-VOID: xem P4. Không bộ ba nào được dùng; thư mục vẫn lưu.
  - REFUSED: pre-flight không đạt, không đo gì, không có dòng `STARTED`, không lấy số thứ tự; chỉ có một dòng `REFUSED` kèm lý do.
- **Buổi bị ngắt** (tiến trình chết trước khi đóng gói): sổ buổi đã có dòng `STARTED`, nên buổi đó đã lấy một số thứ tự và ĐƯỢC
  TÍNH vào trần 8 buổi. `04_verify_raw.py --recover` đóng gói nó (P4). Bộ ba hợp lệ của nó là những bộ ba đã có dòng hoàn chỉnh trong
  `triples.jsonl` (dòng này được ghi sau cùng của bộ ba, bằng một lần ghi rồi fsync); dòng cuối bị đứt, nếu có, được bỏ qua và đếm
  trong `session.json`. Giờ máy của buổi đó tính từ dòng `STARTED` tới checkpoint cuối cùng.
- **Buổi chạm đồng hồ canh 68 phút** (V7): script tự dừng như ở P4; buổi chiếm máy tối đa 70 phút (`#T-WATCH`). Không có luật này
  thì timeout của lượt một mình cho phép một buổi kéo tới 5 giờ (`#T-NOWATCH`); trần giờ máy ở dưới đứng trên chính luật này.
- **REFUSED có hai loại.** Loại "điều kiện" KHÔNG đếm: chưa cắm sạc; chưa đủ 60 phút hoặc đã đủ 2 buổi trong ngày; file khoá đang
  bị giữ; lệnh `--go` không đạt hoặc chưa có IC đạt; ổ đĩa trống dưới 1 GB; máy đã dừng theo luật dừng. Loại "phương pháp" ĐƯỢC
  đếm: mã băm script lệch; `calibration.json` thiếu, hỏng, hoặc phiên bản Python / hệ điều hành đã đổi; smoke test trượt; không giữ
  thức được; thư mục tạm không ghi được; hai bộ đếm của V4 không đọc được; `01_state_check` lỗi; cây git ở phần script không sạch;
  `grep` thấy đường dẫn của cách đo cũ; thuộc tính xuống dòng của `raw/` chưa đặt; file số đo còn bị luật ignore chặn. Bốn mục sau
  cùng là lỗi của bộ mã và thiết lập đã nộp, không phải của lúc bấm chạy, nên chúng được đếm. Mỗi dòng REFUSED in rõ loại của nó.
- **Luật dừng của một máy**: dừng khi có 6 buổi COMPLETE, hoặc khi đã có 8 dòng `STARTED`, hoặc khi hết 21 ngày kể từ buổi tính đầu
  tiên của máy (`#CAL-CAP`), điều nào tới trước. Không có luật "đo thêm vì chưa rõ".
- **Nhịp**: mỗi máy không quá 2 buổi một ngày, buổi sau bắt đầu cách lúc buổi trước kết thúc ít nhất 60 phút; 6 buổi vì thế trải
  trên ít nhất 3 ngày (`#DAYS`). Mục đích là để các buổi rơi vào những trạng thái máy khác nhau. 60 phút, 2 buổi một ngày và "3 lần
  liên tiếp" ở dưới là quy ước, không suy ra từ phép tính nào (`#CONV`).
- **Dừng kỹ thuật**: hai buổi liên tiếp có dưới 8 trên 15 bộ ba hợp lệ (`#TECH-STOP`), hoặc 3 lần REFUSED loại "phương pháp" liên
  tiếp: dừng máy đó. Được một lần sửa (bản bổ sung, reviewer duyệt, chạy lại IC trong trần 3 lượt). Lặp lại lần hai: loại máy.
- **Máy bị loại sau khi đã có buổi tính**: các bộ ba hợp lệ đã có của nó vẫn được phân tích theo đúng bảng nhãn ở P1 (dưới 48 bộ ba
  A/A thì nhãn là KHÔNG ĐỦ DỮ LIỆU). Số phép của họ chính không đổi (luôn là một: Mac), nên mức khoảng của máy còn lại không đổi.
- **Trần cứng**: mỗi máy 8 buổi tính, 3 lượt IC được đếm, 10,33 giờ máy (`#H-CAP-1`); 0 VND.
- **Phân tích**: chạy một lần, sau khi Mac đã dừng (và Y545 đã dừng, nếu nó đã có ít nhất một dòng `STARTED`). Không đổi ngưỡng,
  thước đo chính, hay luật huỷ sau khi buổi tính đầu tiên bắt đầu.
- **Nghiên cứu nhỏ nhất**: một máy, 6 buổi COMPLETE (ít nhất 48, dự kiến 60 bộ ba A/A; 30 bộ ba tiêm), 4,17 giờ máy. Nó đỡ được
  đúng những câu ghi ở P1, mục "Một máy đỡ được gì".

## P7. Thiết bị, ngân sách, phê duyệt

- **Máy đường chính**: `mac_m3pro`, Mac Apple M3 Pro (đọc chỉ-đọc ngày 2026-12-24: macOS 15.7.7, 11 nhân = 5 nhân mạnh + 6 nhân
  tiết kiệm, đang cắm sạc, Python 3.15.3; `protocol_evidence/mac_readonly_commands_stdout.txt`). Đây là máy dùng hằng ngày và là
  máy đang chạy các agent của pipeline.
- **Máy mở rộng (tuỳ chọn)**: `y545`, Lenovo Legion Y545 (Intel Core i7-9750H, Windows 11 Home), trạng thái UNKNOWN; agent không
  tới được; chỉ một người ngồi ở máy mới bấm chạy được.
- `hostname` không ghi vào dữ liệu; mỗi thư mục thô ghi mã máy (`mac` / `y545`) và SHA-256 của hostname.
- **Chi phí**: 0 VND. Không mua, không thuê, không sudo, không cài vào hệ thống.
- **Phê duyệt** (`research_pipeline/NEEDS_USER.md`): H02-Q2-EXCEPTION; H02-BAR-EXCEPTION; H02N1-GO-1 [message removed];
  H02N1-METHOD-1 [message removed];
  H02N1-VENUE-5 [message removed] (duyệt SN Computer Science);
  NO-QUESTIONS-1 [message removed], được ghi
  áp dụng ở điểm 1 là: "the instrument check and the sessions that an agent can start on this Mac M3 Pro are approved (no sudo, no
  installs outside a project venv)".
- **Thứ NO-QUESTIONS-1 không duyệt và file này không làm**: chạy trên Y545 bằng agent; tiền; quyền Admin; cách đo cũ.
- **`00_meta/devices.json` hiện hành** (trường `updated`: 2026-12-24; orchestrator sửa ở commit 5dbcfd378) khớp với file này: Mac
  ghi "PRIMARY and only required measurement machine", Y545 ghi "OPTIONAL EXTENSION ONLY", ngân sách 0. Ở bản vòng 2 đoạn này tả
  bản cũ của file đó; chỗ lệch nay đã hết.

## Phụ lục A — Lệnh và kết quả phải thấy

**Đường chính (Mac), do research-worker chạy từ gốc repo, sau khi reviewer duyệt file này và worker đã nộp script.** Từng dòng dán
được nguyên văn.

```
python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/00_selftest.py
python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/01_state_check.py
python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/02_instrument_check.py
python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/03_session.py
```

**Phần mở rộng (Y545), chỉ khi một người tự làm ở máy đó**, PowerShell thường, sau khi `cd` vào thư mục repo và `git pull origin main`:

```
python research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/00_selftest.py
python research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/01_state_check.py
python research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/02_instrument_check.py
python research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/03_session.py
```

| Lệnh | Dòng cuối phải thấy | Nếu thấy khác |
|---|---|---|
| `00_selftest.py` | `SELFTEST OK` | dừng; đây là lỗi mã, cần bản bổ sung |
| `01_state_check.py` | `STATE CHECK <máy>: class=DEFAULT` hoặc `class=MODIFIED (...)` hoặc `class=UNREADABLE-FIELDS (...)`, rồi `Nothing was changed on this machine.` | cả ba dạng đều hợp lệ |
| `02_instrument_check.py` | bảng IC1-IC14 rồi `INSTRUMENT CHECK <máy>: PASS (14/14)` | `IC NOT STARTED: <lý do>`: không đếm, hết lý do thì chạy lại. `FAIL (k/14): ICx ...`: xem luật "Đếm lượt IC" ở P6 |
| `03_session.py` | mở đầu `Session k of at most 8 on <máy> (COMPLETE so far: c of 6)`; tiến độ `triple 07/15 valid`; kết thúc `SESSION <tên>: COMPLETE, valid triples 15/15 (A/A 10/10)` | `REFUSED (precondition): <lý do>`: không đếm, chưa đo gì, hết lý do thì chạy lại (ví dụ chưa đủ 60 phút, đã 2 buổi hôm nay, chưa cắm sạc). `REFUSED (method): <lý do>`: được đếm; 3 lần liên tiếp là dừng máy. `PARTIAL (<lý do>)`: dữ liệu vẫn được lưu và nộp |

Sau mỗi lệnh có ghi dữ liệu, script in sẵn các dòng để chép (tên thư mục đã điền sẵn):

```
git add -f -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/<tên thư mục vừa tạo>
git commit -m "H02N1 raw: <tên thư mục>" -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/<tên thư mục vừa tạo>
python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --committed research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/<tên thư mục vừa tạo>
git push origin main
```

**Vì sao có `-f` và dòng thứ ba** (sửa điểm N1). `.gitignore` ở gốc repo có luật `*.jsonl`, nên `git add` thường lặng lẽ bỏ lại
`trials.jsonl`, `triples.jsonl`, `diag.jsonl`, `ledger.jsonl` mà vẫn thoát mã 0. `-f` đưa cả các file đó vào. Dòng thứ ba đếm lại
trên chính commit vừa tạo và phải in `COMMITTED <tên thư mục>: n/n manifest files in HEAD, n/n blob hashes match, SHA256SUMS.txt in
HEAD: yes`, với n là số file có tên trong `SHA256SUMS.txt` của thư mục; mã băm tính trên blob của git, không trên cây làm việc.
Nếu nó in `COMMIT INCOMPLETE <tên thư mục>: k/n ...; missing: <tên file>` (mã thoát 1) thì KHÔNG push: chạy lại dòng `git add -f`,
commit thêm một lần bằng dòng thứ hai, rồi chạy lại dòng thứ ba. Trên Y545 dòng thứ ba bắt đầu bằng `python`. Đã thử trên một bản
sao dùng thử của repo với file giữ chỗ, không có số đo (`protocol_evidence/pl_n1_ignore_demo_stdout.txt`): lệnh của bản vòng 2 cho
3/7 và phép kiểm báo đúng bốn file thiếu (mục B); lệnh mới cho 7/7, 4/4 và 3/3 ở ba loại thư mục (mục C).

**Khi `git push` bị từ chối** (máy chủ đã có commit mới; việc này sẽ xảy ra thường vì nhánh main có nhiều commit mỗi ngày): chạy
`git pull --rebase origin main` rồi `git push origin main` lần nữa; lặp tối đa 3 lần. Thư mục thô là file mới nên không có xung
đột. Vẫn bị từ chối thì để nguyên commit ở máy và báo lại: dữ liệu đã an toàn trong repo cục bộ và trong thư mục tạm, không đo
lại. Gặp `index.lock` thì chờ rồi thử lại, không xoá file khoá. `git pull` chỉ được chạy khi không có buổi nào đang chạy.

Trong buổi: không sửa file trong repo của đề tài này; rút sạc thì script tự dừng và báo. Lượt kiểm dụng cụ và các buổi trên Mac
chạy vào bất cứ lúc nào worker được giao, không ai chọn lúc máy rảnh hay bận (mục 0.5). Một máy chỉ một buổi tại một thời điểm.

## Phụ lục B — Bố cục dữ liệu thô, mã băm, và thứ đi vào 03_derived

```
02_experiments/
├── .gitattributes            `* -text`; worker tạo TRƯỚC file thô đầu tiên
├── .gitignore                `!raw/**/*.jsonl`; worker tạo TRƯỚC file thô đầu tiên (gỡ luật `*.jsonl` của gốc repo cho riêng `raw/`)
├── GO.json                   Mac, do worker ghi: mục `ic`; rồi `sessions`, `ic_folder`, `ic_review`, `ic_review_sha256` (P2, P6)
├── protocol_lock.md
├── protocol_evidence/        script tính và stdout của file này (producer)
├── scripts/                  7 file đo + SCRIPTS_SHA256.txt (worker)
└── raw/
    ├── state_<máy>_<UTC>/    state.json, cmd_outputs.txt, README.txt, SHA256SUMS.txt
    ├── ic_<máy>_<UTC>/       ic_result.json, calibration.json, trials.jsonl, README.txt, SHA256SUMS.txt
    └── sess_<máy>_<kk>_<UTC>/
        ├── session.json      máy, số thứ tự buổi, hạt giống, dấu vân tay trạng thái, cờ state_changed, mã băm script, phiên bản
        │                     Python, commit git, giờ bắt đầu và kết thúc (UTC và giờ địa phương), trạng thái buổi và lý do,
        │                     số dòng bị đứt, ai khởi chạy (worker agent / người)
        ├── schedule.json     lịch ngẫu nhiên của buổi, sinh trước khi đo; tái tạo được từ hạt giống
        ├── trials.jsonl      mỗi lượt một dòng: bộ ba, cách bố trí, bên, N, wall_ns, cpu_ns, các khối con, mã kiểm, CPU đã ghim,
        │                     các mốc thời gian phía cha, độ lệch lúc bắt đầu (DUET), mã thoát
        ├── triples.jsonl     mỗi bộ ba một dòng, ghi sau cùng của bộ ba: hợp lệ hay không, lý do V1-V7, hiệu hai bộ đếm của V4
        ├── diag.jsonl        bốn lần đọc mỗi bộ ba: nguồn điện, tải trung bình, tổng %CPU của tiến trình khác, số tiến trình
        │                     từ 50% trở lên, số giây không có thao tác (không đọc được thì NA); không có tên tiến trình
        ├── ledger.jsonl      bản chép sổ buổi của máy tại lúc đóng gói
        ├── README.txt        danh sách file kèm SHA-256 đủ 64 ký tự
        └── SHA256SUMS.txt
```

- Trong lúc chạy, file nằm ở thư mục tạm ngoài repo (`~/.h02n1_staging/`, không cần quyền gì). Khi buổi xong (hoặc khi `--recover`
  đóng gói một buổi bị ngắt): tính mã băm, ghi dấu `FINALIZED`, chép nguyên thư mục vào `raw/`, kiểm lại mã băm sau khi chép.
- **Sổ buổi** (`~/.h02n1_staging/ledger.jsonl`, chỉ ghi thêm): dòng `STARTED` ghi lúc bắt đầu (sau pre-flight, trước phép đo đầu),
  dòng trạng thái ghi lúc kết thúc; mỗi lần REFUSED và mỗi lượt IC cũng có một dòng (kèm `counted` đúng hay sai). Số thứ tự buổi,
  luật 2 buổi một ngày, trần 8 buổi và trần 3 lượt IC đều đọc từ sổ này; mất sổ thì dựng lại được từ tên các thư mục trong `raw/`
  và trong thư mục tạm, và việc dựng lại được ghi thành một dòng trong sổ mới.
- File văn bản: UTF-8, không BOM, xuống dòng LF, mở với `newline="\n"`. Mã băm tính trên byte đã ghi. Worker kiểm lại bằng
  `sha256sum -c` trên worktree sạch với `core.autocrlf=false` (luật `RESEARCH_EXPERIENCE.md` h-06, g-05, g-07).
- **Đầu ra của lệnh hệ điều hành và luật "0 byte CR"** (sửa điểm F6): `01_state_check.py` thu đầu ra của từng lệnh dưới dạng byte,
  ghi SHA-256 của đúng các byte đó vào `state.json`, rồi mới đổi CRLF thành LF và ghi văn bản vào `cmd_outputs.txt`. Vậy "lưu nguyên
  văn" nghĩa là nguyên văn trừ ký tự xuống dòng, và luật 0 byte CR đúng cho mọi file văn bản trong `raw/`.
- **Luật ignore của repo** (sửa điểm N1; `RESEARCH_EXPERIENCE.md` g-06, g-11): có hai lớp, mỗi lớp tự nó đủ. Lớp một:
  `02_experiments/.gitignore` của đề tài, pre-flight kiểm bằng `git check-ignore` (P5). Lớp hai: `git add -f` trong các dòng script
  in ra (Phụ lục A). Sau mỗi commit dữ liệu, `04_verify_raw.py --committed` đếm file trên chính commit đó, nên phép kiểm
  `sha256sum -c` trên worktree sạch ở dòng trên có đủ file để kiểm. `protocol_evidence/pl_n1_ignore_demo_stdout.txt` mục A: repo chặn
  đúng 5 tên của bố cục, đều là `.jsonl`; mục D: khi file `.gitignore` của đề tài đã có thì `git check-ignore` (không có `-v`) không còn báo tên nào.
- `protocol_evidence/` có `.gitattributes` riêng (`* -text`) và `SHA256SUMS.txt`.
- **03_derived**: `metrics.json` (mỗi số có `id`, `value`, `formula`, `numerator`, `denominator`, `source_file`, `ddof`), gồm các
  nhóm id, mỗi nhóm có hậu tố máy `_mac` hoặc `_y545`: `n_*` (đếm buổi theo trạng thái, bộ ba, lý do huỷ, số cặp DUET bị thay, số
  bộ ba theo nhãn YÊN / CÓ NGƯỜI / NỀN BẬN / KHÔNG RÕ), `mae_*`, `rmse_*`, `rho_*` kèm hai cặp cận, `label_*`, `outcome_study`,
  `kappa_*`, `fpr_*`, `coverage_*`, `detect_*`, `mds_*`, `bias_inj_*`, `walltime_*`, `state_*`, `hours_*`, `s1_*` đến `s6_*`. Bảng:
  thiết kế và trạng thái máy; buổi và số bộ ba hợp lệ; kết quả chính và phụ. Hình: phân bố sai số theo cách bố trí và nhãn tình
  trạng máy; `ρ` kèm khoảng; quan hệ hai bên trong cặp DUET. Tổng 6 bảng hình, dưới trần 8 của `00_meta/word_budget.json`.

## Phụ lục C — Đặc tả cho worker

- **Hằng số khoá**: `T0 = 2,0` giây; `R = 10`; làm nóng `0,25 · N_A` vòng cho cả hai bên; một khối con = `N_A / 20` vòng (bên A
  có 20 khối, bên B của cặp tiêm có 21, của cặp đối chứng có 30); tiêm `N_B = 1,05 · N_A`; đối chứng IC `N_B = 1,5 · N_A`; độ lệch
  cho phép 40 ms; timeout một lượt 20 giây; đồng hồ canh buổi 68 phút, đồng hồ canh IC 19 phút; ngưỡng V4 0,1 giây; mỗi buổi 15 bộ
  ba = 5 tải × (2 A/A + 1 tiêm), thứ tự hoán vị ngẫu nhiên; `PYTHONHASHSEED=0`; mức ưu tiên tiến trình để mặc định; bootstrap rút
  `n_h − 1`, B = 10 000, hạt giống 20261224, phân vị 1,25 / 98,75 và 3 / 97.
- **Năm tải** (hằng số dựng dữ liệu cố định, hạt giống 20261224; `N_A` do IC4 hiệu chuẩn theo máy). Mỗi vòng của một tải làm đúng
  cùng một lượng việc, để thời gian tỉ lệ với số vòng theo cách dựng:
  1. `sqlite_agg`: SQLite trong RAM, bảng 20 000 dòng `(id, grp = id % 100, val = (id · 7919) % 1000)`; vòng = một câu
     `SELECT grp, COUNT(*), SUM(val), AVG(val) FROM t WHERE val > 499 GROUP BY grp` (tham số cố định; bản vòng 1 xoay 10 tham số,
     đã bỏ theo ghi nhận G6).
  2. `json_roundtrip`: cấu trúc lồng khoảng 2 000 lá; vòng = `json.loads(json.dumps(obj))`.
  3. `zlib_roundtrip`: bộ đệm 256 KiB trên bảng 64 ký hiệu; vòng = `zlib.decompress(zlib.compress(buf, 6))`.
  4. `sha256_chain`: bộ đệm 1 MiB; vòng = `h = sha256(buf + h).digest()`.
  5. `py_nbody`: mô phỏng 5 vật thể bằng Python thuần; vòng = 200 bước.
  Mã kiểm công việc = SHA-256 của kết quả vòng cuối cùng với số vòng đã chạy. Kích thước đơn vị là cố định; nếu IC4 không đạt vì
  `N_A < 100` thì đó là một bản bổ sung, worker không tự chỉnh. Không mục IC nào thử "thời gian tỉ lệ với số vòng" cho từng tải ở
  mức 5%; việc đó được kiểm ở cuối nghiên cứu bằng sai số trung bình của cặp tiêm theo từng tải (bảng ở P1).
- **Tải đối chứng `sleep_ctl`** (chỉ dùng ở IC13): vùng bấm giờ là một lần `time.sleep(1.0)`; không làm nóng.
- **Một lượt** (`h02n1_child.py`): (Windows) đặt và đọc lại mặt nạ nhân; dựng dữ liệu; làm nóng; in `READY`; chờ `GO` trên stdin;
  ghi `time.time_ns`, `process_time_ns`, `perf_counter_ns`; chạy N vòng, ghi mốc sau mỗi khối con; in một dòng JSON; thoát 0.
  Cả ba cách bố trí dùng đúng đường mã này; khác nhau chỉ ở việc tiến trình cha cho chạy một hay hai tiến trình con cùng lúc.
- **DUET**: cha khởi chạy hai con (thứ tự ngẫu nhiên), chờ cả hai `READY`, ghi `GO` cho hai con liền nhau (thứ tự ngẫu nhiên).
  Độ lệch lúc bắt đầu = hiệu hai mốc bắt đầu theo đồng hồ mà IC3 đã chọn cho máy đó. Ở IC14, lệnh `GO` thứ hai được ghi sau khi
  cha ngủ 0,200 giây.
- **Bộ đếm**: mọi số đọc là nano giây nguyên; đổi sang giây chỉ qua một hàm trong `h02n1_lib.py`; mỗi ngưỡng là một hằng số có tên
  và một hàm cổng riêng, selftest thử tại hai phía của ngưỡng. V4 và V7 trên Mac dùng `time.clock_gettime_ns` với
  `CLOCK_MONOTONIC_RAW` và `CLOCK_UPTIME_RAW`; trên Y545 dùng `QueryPerformanceCounter` và `QueryUnbiasedInterruptTime` của
  `kernel32` qua `ctypes`.
- **Đồng hồ canh**: tiến trình cha chỉ dừng các tiến trình con do chính nó sinh ra; không đụng tiến trình nào khác.
- **Đọc tải** (mục 0.5): bốn lần mỗi bộ ba; không ghi tên tiến trình, tiêu đề cửa sổ hay đường dẫn; đọc lỗi thì `NA`.
- **Y545**: hai CPU logic dùng để ghim là chỉ số 4 và 8 trên 12 (giả định hai luồng của một nhân mang chỉ số liền nhau: UNVERIFIED
  trên máy này; IC ghi số CPU logic, khác 12 thì dùng hai chỉ số chẵn gần `n/3` và `2n/3`).
- **Ước lượng** nằm một chỗ (`h02n1_lib.py`), dùng chung cho IC10 và `compute_metrics.py`; phân vị t tính bằng tích phân số,
  selftest so với `pl_calc_stdout.txt#TQ`.
- Sau khi `SCRIPTS_SHA256.txt` được nộp, sửa script là một bản bổ sung phải qua reviewer. Không sửa, không commit phần script,
  không chạy test của đề tài trong lúc một buổi đang chạy trên máy đó (`RESEARCH_EXPERIENCE.md`, bài học H02 2026-12-15).
- Để dòng `grep` của P5 không từ chối chính bộ script của đề tài (ghi nhận J1), không file nào dưới `scripts/` và `03_derived/` được
  viết liền tên thư mục cũ, kể cả trong chú thích, và script chạy dòng `grep` đó ghép tên lúc chạy bằng
  `"_".join(("h02", "cross", "hardware", "latency"))`, không bằng dấu `+` giữa hai chuỗi, vì Python ghép sẵn chúng vào file `.pyc`.
- Ghi nhận G10 của reviewer (xem mã trước lần chạy đầu) là việc orchestrator quyết; file này không đặt thêm cổng.

## Phụ lục D — Bằng chứng của file này (`02_experiments/protocol_evidence/`)

| File | Là gì | Lệnh chạy lại |
|---|---|---|
| `pl_calc.py` → `pl_calc_stdout.txt` | mọi con số dẫn xuất không phải mô phỏng; nhãn `[ID]` là thứ file này dẫn tới | `python3 pl_calc.py` |
| `pl_size_sim.py` → `pl_size_sim_stdout.txt` | vòng 2: mức sai lầm và lực của luật đã khoá, một máy; chọn hai mức khoảng (giai đoạn A) rồi kiểm lại (giai đoạn B) | `python3 pl_size_sim.py` (khoảng 35 đến 60 phút, thư viện chuẩn, hạt giống cố định, 10 tiến trình) |
| `pl_size_summary.py` → `pl_size_summary_stdout.txt` | các khoảng nhỏ nhất - lớn nhất đọc cơ học từ stdout trên; nhãn `[S-...]` | `python3 pl_size_summary.py` |
| `pl_power_sim.py` → `pl_power_sim_stdout.txt` | vòng 1; chỉ còn dùng cho phép so MAE với RMSE. Mức sai lầm và lực trong file này thuộc luật cũ, đã bị thay | `python3 pl_power_sim.py` |
| `pl_n1_ignore_demo.py` → `pl_n1_ignore_demo_stdout.txt` | vòng 3 (N1): thử các lệnh commit của Phụ lục A trên một bản sao dùng thử của repo với file giữ chỗ; không có số đo, không ghi gì vào repo thật | `python3 pl_n1_ignore_demo.py` |
| `pl_n4_preflight_verbatim.py` → `pl_n4_preflight_verbatim_stdout.txt` | loạt s2 (N4): lấy lệnh và ô "Kết quả phải thấy" từ chính bảng P5 của file này, chạy nguyên văn trên một bản sao dùng thử với file giữ chỗ, ở thiết lập đúng và thiết lập thiếu; không có số đo | `python3 pl_n4_preflight_verbatim.py` |
| `pl_refcheck.py` → `pl_refcheck_stdout.txt` | kiểm các nhãn `#ID`, bảng xác suất ở P1, các con số đầu bảng và các câu trích trong file này có đúng trong nguồn không | `python3 pl_refcheck.py` |
| `tosem_3838807_access.py` → `tosem_3838807_access_stdout.txt` | nhật ký truy cập bài 10.1145/3838807 và tóm tắt Crossref | `python3 tosem_3838807_access.py` (phần A1-A4 cuối file là nhật ký gõ tay của kết quả công cụ) |
| `mac_readonly_commands_stdout.txt` | vòng 1: các lệnh đọc trạng thái trên Mac có tồn tại và in ra gì; không phải phép đo | xem đầu file |
| `mac_round2_docs_stdout.txt` | vòng 2: đoạn `man clock_gettime` về các bộ đếm của V4; hai hằng số có trong Python; các lệnh đọc tải có tồn tại; `powermode` không có | xem đầu file |
| `win_clock_docs_log.txt` | vòng 2: nhật ký gõ tay của một lần tải trang Microsoft Learn về `QueryUnbiasedInterruptTime` | — |
| `SHA256SUMS.txt`, `.gitattributes` | mã băm các file trên; `* -text` | `shasum -a 256 -c SHA256SUMS.txt` |

## Phụ lục E — Bảng Trước → Sau (vòng 2)

| Mã | Trước (bản 00792b313) | Sau (bản này) | Chỗ trong file | Bằng chứng chạy hoặc mở ở lượt này |
|---|---|---|---|---|
| F1 | ghi "α = 0,05 cho cả họ", Bonferroni theo M; luật thật cho 0,074 đến 0,089 (hai máy) và 0,064 đến 0,078 (một máy) theo mô phỏng của reviewer (`06_reviews/review_protocol_round1.md` mục 4, F1); không có dòng báo nhầm cho M = 1 | họ chính có đúng một phép (Mac); bootstrap rút `n_h − 1`; mức danh nghĩa 97,5% và 94% chọn bằng luật cố định; báo nhầm một máy 0,0308 đến 0,0387, xấu nhất cộng 2 sai số Monte Carlo 0,0414; con số "hai máy" 0,0607 đến 0,0759 được in và Y545 bị đưa ra ngoài họ chính; bảng lực và phần tóm tắt theo số mới | P1 "Khoảng tin cậy của ρ và mức sai lầm", bảng xác suất, Tóm tắt | `pl_size_sim.py` (20 000 máy giả mỗi tình huống, B = 10 000), `pl_size_summary.py` |
| F2 a | "cặp đối chứng +50% sẽ lộ lỗi đơn vị" | câu đó bị rút; nêu rõ `e` và `ρ` không đổi dưới lỗi đơn vị chung; thêm IC13 (thời lượng biết trước) và IC14 (độ lệch biết trước), cận dưới 30 giây ở IC11, phép thử hàm cổng trong selftest; ghi thứ còn không phát hiện được | P4 "Lỗi đơn vị", P6 bảng IC | `pl_calc.py` dòng `IC-CTL-BUG`, `IC-DUR`, `IC-SKEWCTL`, `IC-TMIN` |
| F2 b | V4 so `time.time_ns` với `perf_counter_ns`, ngưỡng 2 giây; không nổ được trên Windows | V4 so một bộ đếm có đếm lúc ngủ với một bộ đếm không đếm, riêng cho từng hệ điều hành, ngưỡng 0,1 giây; ghi rõ không thử được bằng thực nghiệm và hệ quả nếu sót; bỏ "máy treo" | P4 "Luật V4", IC1 | `man clock_gettime` trên máy này (`mac_round2_docs_stdout.txt`); trang Microsoft Learn (`win_clock_docs_log.txt`); `pl_calc.py` dòng `V4-THR` |
| F3 | khoảng 95% của κ không có cách tính | bảng "cách tính khoảng của từng đại lượng": κ dùng cùng 10 000 lần lặp bootstrap, phân vị 2,5 và 97,5; ghi rõ mức phủ chưa mô phỏng và nhãn của κ là nhãn mô tả | P1 "Kết quả phụ và cách tính khoảng" | — (lựa chọn thiết kế; không có số mới) |
| F4 a | máy bị loại giữa chừng: M và dữ liệu của nó chưa viết | số phép của họ chính luôn là một (Mac); dữ liệu của máy bị loại vẫn được phân tích theo bảng nhãn; Mac bị loại trước khi có buổi tính là R-D | P1 "Họ kiểm định chính", P6 "Máy bị loại" | — |
| F4 b | 70 phút chỉ là một con số | luật V7: đồng hồ canh 68 phút, script tự dừng tiến trình con của nó, bộ ba dở bị huỷ, buổi PARTIAL (TIME), chiếm máy tối đa 70 phút; IC có đồng hồ canh 19 phút | P4 hàng V7, P6 | `pl_calc.py` dòng `T-WATCH`, `T-NOWATCH`, `T-IC`, `H-CAP-1` |
| F4 c | buổi bị ngắt: không ai đóng gói, không rõ có tính vào trần không | dòng `STARTED` ghi lúc bắt đầu nên buổi được tính vào trần 8; `04_verify_raw.py --recover` đóng gói; luật cho dòng bị đứt; giờ máy tính tới checkpoint cuối | P4, P6 "Buổi bị ngắt", Phụ lục B | — |
| F4 d | "3 lần REFUSED liên tiếp" không phân biệt lý do; lượt IC trượt do người bấm | hai loại REFUSED, chỉ loại "phương pháp" được đếm; `IC NOT STARTED` không đếm; lượt IC trượt ở mục nhạy với tải được chạy lại một lần không cần sửa mã; nêu ở Phụ lục A | P6 "REFUSED có hai loại", "Đếm lượt IC", Phụ lục A | — |
| F4 e | buổi chạy bù: thứ tự, số thứ tự, dòng mở đầu chưa viết | không có vị trí riêng: số thứ tự kế tiếp, hạt giống theo số thứ tự, dòng mở đầu `Session k of at most 8 ... (COMPLETE so far: c of 6)`; lịch "để yên / đang dùng" đã bỏ nên không còn "cùng điều kiện" | P6 "Sổ buổi và số thứ tự" | — |
| F5 | lệnh dùng chữ tắt `T/`; không có chỉ dẫn khi push bị từ chối; "64-bit" không đọc được ở Bước 0 | mọi lệnh viết đủ đường dẫn; có đoạn "Khi `git push` bị từ chối"; Bước 0 có lệnh in phiên bản và số bit | Phụ lục A, P5, mục 0.4 | — |
| F6 | 256 MB và 2 giây không có dòng tính; "lưu nguyên văn" đụng luật 0 byte CR | mỗi ngưỡng có dòng tính (`IC-MEM`, `V4-THR`, `DISK`); các quy ước không suy ra từ phép tính được gọi đúng tên (`CONV`); luật cho CR trong `cmd_outputs.txt` | P4, P5, P6, Phụ lục B | `pl_calc.py` |

Ghi nhận không chặn cổng G1-G12: **nhận** G1 (đọc kết cục chính cùng S2; ghi ở P1), G2 (giới hạn câu trả lời RQ1; P1), G3 (số
trang hai câu neo, dẫn theo file của reviewer; P1), G4 (`powermode` không có trên Mac; mục 0.4), G5 (COMPLETE đòi ít nhất 8 bộ ba
A/A hợp lệ; P6), G6 (bỏ xoay tham số ở `sqlite_agg`; phần "thử tỉ lệ theo từng tải ở IC" thì KHÔNG nhận, lý do ở Phụ lục C), G7
(IC10 chỉ chứng minh dấu và cỡ thô; P6), G8 (Python từ 3.10; đồng hồ dự phòng phải có độ phân giải ≤ 1 ms; IC3), G9 (đọc nguồn 4
lần mỗi bộ ba và ghi rõ khe còn lại; P4), G11 (ghim phiên bản matplotlib; P2), G12 (nguồn của con số 0,234; chú thích trong
`pl_calc.py`). **Để lại** G10 (thứ tự xem mã): thuộc quyền orchestrator và reviewer.

Thay đổi không do mã F nào, do NO-QUESTIONS-1: Mac thành đường chính, Y545 thành phần mở rộng tuỳ chọn; bỏ mọi bước chờ câu trả
lời; buổi trên Mac do worker bấm chạy; bỏ lịch "buổi để yên / buổi đang dùng", thay bằng số ghi tình trạng máy (mục 0.5); bỏ câu
về xác suất tự chấm của producer.

## Phụ lục F — Bảng Trước → Sau (vòng 3): từng dòng đã đổi so với bản 27e9ec20a

Vòng 3 chỉ sửa bốn điểm của `06_reviews/review_protocol_round2.md` mục 8. Số dòng lấy từ `git diff -U0 27e9ec20a` trên file này;
`protocol_evidence/pl_refcheck.py` mục 8 đối chiếu từng khối đổi với bảng. Ngoài các dòng dưới đây và chính phụ lục này, file không đổi.

| Dòng ở 27e9ec20a | Dòng ở bản này | Mã | Trước | Sau |
|---|---|---|---|---|
| 1 | 1 | — | tiêu đề ghi "bản nộp reviewer vòng 2" | ghi "vòng 3" |
| — | 7 | — | (không có) | một dòng nói vòng 3 chỉ sửa bốn điểm và dẫn tới phụ lục này |
| 400 | 401 | N1 | hàng `04_verify_raw.py` ở P2 có các cờ `--scripts`, `--go`, `--ic`, `--recover` | thêm cờ `--committed <thư mục>` |
| 409-410 | 410-414 | N2 | "`GO.json` ghi mã mục ... thêm đường dẫn file của reviewer"; không nói ai ghi | research-worker ghi, hai lần; nêu từng mục (`ic`, `sessions`, `ic_folder`, `ic_review`, `ic_review_sha256`); reviewer không ghi |
| 516 | 520-521 | N1, N2 | một hàng pre-flight "Được phép chạy", in `GO OK mac NO-QUESTIONS-1 <file của reviewer về IC>` | thêm hàng "File số đo không bị luật ignore của repo chặn" (`git check-ignore`); hàng "Được phép chạy" in thêm `result=CHẤP THUẬN ic=<thư mục ic_>` |
| 561-562 | 566-574 | N2 | GO khi "reviewer đã xét bằng chứng của lượt IC" | GO chỉ khi phán quyết là CHẤP THUẬN; TRẢ VỀ hay BÁC BỎ thì không buổi nào; worker ghi `GO.json` sau phán quyết; liệt kê bốn thứ lệnh `--go` kiểm ở file phán quyết |
| 582 | 594 | N2 | loại "điều kiện" có "thiếu mục `GO.json`" | đổi thành "lệnh `--go` không đạt" (gồm cả thiếu mục) |
| 584 | 596-598 | F4 d | loại "phương pháp" kết thúc ở "`01_state_check` lỗi"; ba dòng pre-flight chưa có loại | thêm: cây git ở phần script không sạch; `grep` thấy đường dẫn cách đo cũ; thuộc tính xuống dòng của `raw/` chưa đặt; file số đo còn bị luật ignore chặn; cả bốn được đếm, kèm lý do |
| 616-618 | 630-632 | N3 | tả `devices.json` theo bản cũ ("not yet confirmed ...", "User must answer ...") | trích `devices.json` hiện hành ("PRIMARY and only required measurement machine", "OPTIONAL EXTENSION ONLY") |
| 651 | 665 | N1 | `git add <thư mục>` | `git add -f -- <thư mục>` |
| — | 667 | N1 | (không có) | dòng `04_verify_raw.py --committed <thư mục>` giữa commit và push |
| — | 671-679 | N1 | (không có) | đoạn "Vì sao có `-f` và dòng thứ ba": dòng phải in, việc làm khi thiếu file, kết quả thử trên bản sao dùng thử |
| 669 | 693-694 | N1, N2 | cây thư mục: dòng `GO.json` chỉ ghi "mã mục ... và đường dẫn file của reviewer" | thêm dòng `.gitignore` (`!raw/**/*.jsonl`, worker tạo trước file thô đầu tiên); dòng `GO.json` ghi ai ghi và các mục |
| — | 727-731 | N1 | (không có) | gạch đầu dòng "Luật ignore của repo": hai lớp, phép đếm sau commit |
| — | 788 | N1 | (không có) | hàng `pl_n1_ignore_demo.py` trong bảng bằng chứng ở Phụ lục D |

Thư mục `protocol_evidence/`: thêm `pl_n1_ignore_demo.py` và `pl_n1_ignore_demo_stdout.txt` (N1); sửa `pl_refcheck.py` (hai câu trích
`devices.json` đổi theo bản hiện hành, N3; thêm mục 8 và 9 cho bảng này và cho N1, N2) cùng stdout của nó; `SHA256SUMS.txt` tính lại.
KHÔNG đổi: `pl_size_sim.py` (SHA-256 `6a20f5b2fd035579e45409e81ed37661c885b5be4c070abc66f593371bccfec1`) và `pl_size_sim_stdout.txt`
(`b2f5337cdcd6a5433950dac2787c6a5d83cfe35d87dde6c9157b6b0362110ecb`), nên không cần chạy lại mô phỏng; các file bằng chứng còn lại
cũng giữ nguyên. Chín ghi nhận không chặn cổng H1-H9 của vòng 2: không sửa ở vòng này, vì vòng 3 chỉ xét bốn điểm.

## Phụ lục G — Bản bổ sung ngày 2026-12-24 (loạt xét s2, chỉ điểm N4): từng dòng đã đổi so với bản aabaeaba1

Nguồn: `06_reviews/review_protocol_round3.md` mục 4, 8 và 11. Số dòng lấy từ `git diff -U0 aabaeaba1` trên file này;
`protocol_evidence/pl_refcheck.py` mục 8 đối chiếu từng khối đổi với bảng. Ngoài các dòng dưới đây và chính phụ lục này, file không
đổi: không ngưỡng, hằng số, luật huỷ, thiết kế hay phép thống kê nào bị đụng tới. Ở Phụ lục F, "bản này" là bản aabaeaba1.

| Dòng ở aabaeaba1 | Dòng ở bản này | Mã | Trước | Sau |
|---|---|---|---|---|
| 1 | 1 | — | tiêu đề ghi "bản nộp reviewer vòng 3" | ghi "bản nộp reviewer loạt s2 vòng 1" |
| 7 | 7 | — | chỉ nói vòng 3 sửa gì | thêm một câu dẫn tới phụ lục này |
| 520 | 520 | N4 | lệnh `git check-ignore -v ...`, kết quả phải thấy "không dòng nào"; lệnh đó in một dòng và thoát mã 0 ở cả hai thiết lập, có hay thiếu file `.gitignore` của đề tài | bỏ cờ `-v`; kết quả phải thấy "không dòng nào, mã thoát 1"; ghi thêm kết quả khi thiếu file `.gitignore` của đề tài (in lại đường dẫn, mã thoát 0) |
| 731 | 731 | N4 | nói `git check-ignore` không còn báo tên nào, không nói dạng lệnh | ghi rõ là dạng không có `-v` |
| — | 778-780 | J1 | (không có) | một câu chỉ cách viết script để dòng `grep` (dòng 518) không từ chối chính bộ script; dòng 518 và kết quả phải thấy của nó không đổi |
| — | 792 | N4 | (không có) | hàng `pl_n4_preflight_verbatim.py` trong bảng bằng chứng ở Phụ lục D |

**Đã chạy nguyên văn gì** (`protocol_evidence/pl_n4_preflight_verbatim_stdout.txt`; lệnh và kết quả phải thấy được lấy từ chính bảng
P5, không gõ lại). Dòng 520: thiết lập đủ thì đúng ô kết quả, thiếu file `.gitignore` của đề tài thì khác cả đầu ra lẫn mã thoát;
cùng phép thử áp lên lệnh cũ của bản aabaeaba1 thì báo không đạt, tức là phép thử này bắt được lỗi N4. Các dòng 516, 518, 519 đúng ô
kết quả khi thiết lập đủ và không đúng khi thiết lập bị làm hỏng; dòng 525 đúng ô kết quả. Dòng 526 chạy được, nhưng phiên bản phải
khớp nằm trong `calibration.json` chưa có, nên chưa so được. Không dòng nào khác phải sửa.

**Chưa chạy được 11 dòng**: 517, 521, 522, 529 gọi script chưa viết; 523, 524, 527, 528, 530, 531, 532 không in lệnh nào, là phép tự
kiểm nằm trong script chưa viết. Các dòng đó chỉ được thử khi worker nộp script. Mọi lần chạy ở đây là trên chiếc Mac; chưa dòng nào
được thử trên Y545, kể cả việc cửa sổ PowerShell ở đó có lệnh `grep` cho dòng 518 hay không.

Thư mục `protocol_evidence/`: thêm `pl_n4_preflight_verbatim.py` và stdout của nó; sửa `pl_refcheck.py` (mục 8 đối chiếu cả hai bảng
F và G; mục 9 theo lệnh mới; thêm mục 10 cho N4) cùng stdout của nó; `SHA256SUMS.txt` tính lại. Mọi file khác giữ nguyên SHA-256,
gồm `pl_size_sim.py` và `pl_size_sim_stdout.txt`.

## Điều chưa xác minh (nói trước để reviewer khỏi phải tìm)

- Mọi thời lượng ở P3 là số học từ giả định (0,30 giây khởi chạy, v.v.); IC11 là phép kiểm bằng số đo.
- Luật V4 chưa từng nổ thật trên máy nào; nó đứng trên tài liệu của hệ điều hành (P4).
- `HIDIdleTime` có phản ánh đúng "có người đang thao tác" trên máy này hay không: chỉ mới biết khoá đó tồn tại. Nếu nó không đáng
  tin, nhãn `CÓ NGƯỜI` sai; nhãn chỉ dùng để mô tả.
- Mac không ghim được nhân: mới ở mức tóm tắt tìm kiếm.
- Mọi thứ về Y545: trạng thái, có Python từ 3.10 và repo hay không, dạng chữ đầu ra của các lệnh, đường dẫn registry, cách đánh số
  CPU, độ dài một nhịp đồng hồ, việc `QueryUnbiasedInterruptTime` gọi được từ tài khoản thường. Chưa ai đọc máy đó.
- Bài 10.1145/3838807: chỉ đọc tóm tắt. Ba nhánh tra trùng (Semantic Scholar chuỗi N12, danh sách trích dẫn trên Google Scholar,
  DBLP) vẫn CHƯA TRA, đi tiếp theo H02-SCOOP-EXCEPTION.
- Phân phối thật của sai số trên máy này: chưa biết; mức sai lầm và lực ở P1 là mô phỏng trên hai phân phối giả định. Mức phủ của
  các khoảng mô tả (κ và các tỉ số phụ) chưa được mô phỏng.
- Sẽ có bao nhiêu bộ ba rơi vào lúc máy có người dùng hoặc nền bận: không ai biết trước (mục 0.5).
- SEQ ở đây là dạng nhẹ nhất (hai khối liền nhau trong khoảng một phút). Đo hai phiên bản cách nhau hàng giờ sẽ chịu trôi nhiều
  hơn; kết quả ở đây vì thế là cận dưới cho bất lợi của SEQ.
- Phiên của các agent chạy trên chính chiếc Mac được đo. Đó là tình trạng thật của máy này, nhưng nó có nghĩa là "máy dùng hằng
  ngày" ở đây gồm cả việc chạy agent, và bài phải ghi như vậy.

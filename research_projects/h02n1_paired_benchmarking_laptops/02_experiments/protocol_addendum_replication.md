# Bản bổ sung có ngày: loạt đo lặp lại trên Mac, 26-27/12/2026 — h02n1_paired_benchmarking_laptops

> Soạn 2026-12-25, research-producer. CHƯA được duyệt; cổng `protocol_rep` (research-reviewer, tối đa 3 vòng), bản cho vòng 2, thay đổi ở mục 8. Duyệt xong là khoá.
> Lệnh của user, 25/12: [message removed]
> (`research_pipeline/NEEDS_USER.md`, H02N1-REP-1). `P:599` là dòng 599 của `protocol_lock.md`.

## 0. Nói thẳng trước

- **Loạt này được thêm giữa chừng.** Lúc soạn, loạt chính đã có 4 trên 6 buổi COMPLETE (24-25/12); buổi 5 và 6 chưa đo. Chưa ai tính một ước
  lượng nào. Tôi chỉ xem trạng thái, giờ và số bộ ba hợp lệ của bốn buổi; không mở `trials.jsonl`, không xem số đọc tải của máy.
- **Loạt chính không đổi gì**: 6 buổi COMPLETE, nhịp cũ, một phép kiểm định chính duy nhất. Buổi lặp lại không cộng vào, không thay, không đổi
  nhãn hay kết cục R-A đến R-D của nó. Không có phép gộp hai loạt ở bất kỳ đâu.
- Loạt này không làm nghiên cứu thành hai máy, và không phải một nhóm khác lặp lại: cùng máy, cùng mã, cùng hiệu chuẩn. Một lỗi có sẵn trong
  cách đo sẽ lặp lại y nguyên. Nó chỉ trả lời: **đo lại toàn bộ thì có ra cùng câu trả lời không?**
- Không dùng cách đo H02 cũ. 0 đồng, không sudo, không cài gì, không đổi thiết lập nào.

## 1. Thiết kế

| Điều | Chốt | Vì sao |
|---|---|---|
| Số buổi | **18, cố định**: 3 khối liền nhau, mỗi khối 6 buổi theo thứ tự bắt đầu (101-106, 107-112, 113-118) | Mỗi khối bằng đúng loạt chính (60 bộ ba A/A), nên đó là "đo lại tất cả" ba lần. Khi hai loạt thật sự giống nhau, 18 buổi cho kết luận KHỚP với xác suất 0,82 đến 0,96; chỉ 6 buổi thì 0,58 đến 0,90 (Phụ lục) |
| Một buổi | y hệt buổi chính: 15 bộ ba, cùng bảy script, cùng số vòng lặp, cùng luật huỷ V1-V7, đồng hồ canh 68 phút | chỉ đổi thứ user yêu cầu đổi |
| Khoảng nghỉ | buổi sau bắt đầu ít nhất **10 phút** sau khi buổi trước kết thúc; không giới hạn số buổi một ngày | user yêu cầu đo liên tục. 10 phút là quy ước. Loạt chính nghỉ 60 phút, tối đa 2 buổi một ngày: đây là một khác biệt, máy có thể còn ấm hơn |
| Lịch | bắt đầu sớm nhất: khi loạt chính đã dừng theo P:599 (nó luôn được ưu tiên, kể cả nếu cần buổi 7), đã qua 60 phút từ buổi chính cuối, và bản này cùng mã của nó đã được duyệt. Buổi đầu muộn nhất: **CN 27/12 lúc 18:00**. Không buổi nào bắt đầu sau **CN 27/12 lúc 22:30** | user dùng lại máy từ thứ Hai. Để đủ 18 buổi, buổi đầu phải bắt đầu trước khoảng 09:30 Chủ nhật; muộn hơn thì số buổi do đồng hồ cắt, không do kết quả |
| Thời gian | dự kiến **10,7 giờ máy**, trải 13,5 giờ; trần **21,0 giờ máy** (18 × 70 phút) | buổi chính dài nhất tới nay chiếm máy 35,6 phút |
| Hạt giống | số buổi 101-118 qua đúng hàm của loạt chính | 26 hạt giống và 26 lịch (buổi 1-8 và 101-118) đều khác nhau: đã thử |

**Kiểm dụng cụ: không làm lượt mới.** P:105-107 và `review_ic_round1.md` mục 6.4 chỉ đòi lượt mới khi hệ điều hành, Python hoặc một trong bảy
script đổi, hay sau dừng kỹ thuật. Dùng lại `ic_mac_20261224T115612Z` và số vòng lặp của nó, để hai loạt làm đúng cùng một lượng việc. Mỗi buổi vẫn
tự chạy smoke test và kiểm hiệu chuẩn. Loạt này dùng 0 lượt trong trần 3 (đã dùng 1). Nếu có điều gì đòi lượt mới thì loạt này kết thúc, không
tiêu lượt của loạt chính.

**Luật dừng và buổi hỏng.** Dừng khi đủ 18 buổi đã bắt đầu, hoặc hết khung giờ. Không có buổi chạy bù.

| Chuyện | Làm gì |
|---|---|
| COMPLETE | nghỉ 10 phút, buổi kế tiếp |
| PARTIAL | giữ, dùng bộ ba hợp lệ, tính là một trong 18; nghỉ 10 phút, buổi kế tiếp |
| Bị ngắt (đã có dòng `STARTED`; tiến trình chết, máy khởi động lại, mã thoát lạ) | lần gọi `rep_session.py` kế tiếp đóng gói nó thành PARTIAL (INTERRUPTED) **trước mọi dòng R và mọi luật dừng** (mục 5). Sau một buổi bị ngắt luôn có lần gọi đó, kể cả khi R8, R9 không còn đạt, đã đủ 18 buổi hay đã hết khung giờ; máy khởi động lại thì worker khởi chạy lại chuỗi. Tính là một trong 18; được đo tiếp nếu macOS còn 24G720 và Python còn 3.15.3 |
| Tiến trình buổi còn sống sau **70 phút** kể từ lúc chuỗi khởi chạy nó | chuỗi giết đúng nhóm tiến trình của buổi đó (SIGKILL), không đụng tiến trình nào khác. Đã có `STARTED` thì xử như "Bị ngắt", chưa có thì như dòng kế dưới |
| Mã thoát khác 0 mà lần gọi đó không thêm dòng `STARTED` hay `REFUSED` nào vào sổ (thí dụ thư mục tạm không ghi được, mã 3) | xử như REFUSED loại phương pháp. Vì vậy chuỗi xét mã thoát và các dòng sổ mới của lần gọi, không chỉ dòng cuối |
| REFUSED, loại điều kiện | không tính; thử lại sau 10 phút, tới hết khung giờ |
| REFUSED, loại phương pháp | dừng chuỗi. Được khởi chạy lại một lần nếu gỡ được lý do mà không sửa script nào; lần thứ hai thì loạt kết thúc |
| INTEGRITY-VOID; hai buổi liền dưới 8 bộ ba hợp lệ; macOS hoặc Python đổi | loạt kết thúc. Dữ liệu đã có vẫn giữ và vẫn báo cáo |

Rủi ro biết trước: máy đang bật tự cài cập nhật macOS (`AutomaticallyInstallMacOSUpdates = 1`), có thể khởi động lại trong đêm. Bản này không đổi thiết
lập đó. Nếu xảy ra, loạt lặp lại ngắn đi và bài ghi đúng số buổi.

## 2. Máy để không khác máy dùng hằng ngày ở đâu

- Loạt chính đo chiếc máy trong đời sống thường, không ai sắp đặt (mục 0.5). Loạt này đo lúc user không dùng máy, và từ buổi đầu tới buổi
  cuối **không agent nào chạy việc khác trên Mac**: không commit, không pull, không biên dịch. Phiên chính vẫn mở nhưng chỉ đứng chờ. Đó là tình trạng được sắp đặt, nên hai loạt không được gộp.
- Tình trạng thật vẫn đo bằng bốn lần đọc mỗi bộ ba và bốn nhãn cũ, không huỷ gì theo nhãn. Chỉ được gọi loạt này là "máy yên" nếu ít nhất 80% bộ ba
  A/A hợp lệ mang nhãn YÊN (80% là quy ước); nếu không thì gọi "máy không có người dùng" và in số từng nhãn. Có ai chạm máy thì dữ liệu vẫn giữ.
- Hai loạt khác nhau cùng lúc ở ba thứ: người và agent dùng máy, khoảng nghỉ, ngày đo. Khi lệch, **không tách được** thứ nào gây ra.

## 3. So với loạt chính (khoá trước khi có số)

Mọi ước lượng tính bằng đúng hàm và lựa chọn của `compute_metrics.py` và `ANALYSIS_CHOICES.md`.

**Phép so chính, đúng một phép.** `ρ = MAE_SEQ / MAE_DUET` như P:235. `D = ln ρ_lặp − ln ρ_chính`, với `ρ_lặp` tính trên mọi bộ ba A/A hợp lệ của
các buổi lặp lại. Bootstrap `n_h − 1` riêng từng loạt, B = 10 000; hạt giống 20261224 cho loạt chính, 20261226 cho loạt lặp lại; `D*` là hiệu của hai giá
trị cùng số thứ tự; phân vị theo `L.pct`. Xét đúng thứ tự:

| Kết quả | Điều kiện |
|---|---|
| **KHÔNG ĐỦ ĐỂ SO** | một trong hai loạt có dưới 48 bộ ba A/A hợp lệ |
| **LỆCH** | khoảng 97,5% của D (phân vị 1,25 và 98,75) không chứa 0; hoặc một loạt có nhãn ADV còn cả loạt kia REV |
| **KHỚP trong phạm vi 2 lần** | không LỆCH, và khoảng 94% của D (phân vị 3 và 97) nằm trọn trong (−ln 2 ; ln 2) |
| **CHƯA RÕ** | còn lại |

- Hai mức 97,5% và 94% là hai mức đã khoá của loạt chính. Biên 2 lần chứ không phải 1,5: loạt chính chỉ có 60 bộ ba, nên với biên 1,5 hai loạt giống hệt
  nhau cũng chỉ được gọi KHỚP với xác suất 0,11 đến 0,47.
- Mô phỏng, 18 buổi (Phụ lục): giống nhau thật mà báo LỆCH 0,031 đến 0,033. `ρ` thật lệch 2 lần: báo LỆCH 0,87 đến 0,98, báo nhầm KHỚP 0,02 đến 0,03. **Lệch 1,5
  lần thì vẫn bị gọi KHỚP với xác suất 0,32 đến 0,35**, nên bài phải viết đủ chữ "trong phạm vi 2 lần" và in D kèm hai khoảng.

**Mô tả kèm theo, không có chữ "khớp" hay "lệch"**: `ρ_lặp` với hai khoảng và nhãn EQ / ADV / REV / INC của P:360-368 (nhãn của cả hai loạt lấy từ hàm gốc, hạt giống 20261224; 20261226 chỉ dùng cho D), cho cả loạt và cho từng khối; bao nhiêu khối
cùng nhãn với loạt chính; tỉ số MAE lặp / chính của từng cách bố trí với khoảng 95% danh nghĩa; `κ`, tỉ lệ báo động giả, độ phủ, sai số trung bình của cặp
tiêm 5%, đặt cạnh số của loạt chính; D chỉ trên bộ ba YÊN của cả hai loạt, nếu mỗi bên có ít nhất 12.

## 4. Bài báo viết gì

Kết luận của bài do loạt chính quyết định. Loạt lặp lại được báo cáo **ở mọi kết quả**, trong cùng một mục riêng, với câu "thêm sau khi đã có 4 trên 6 buổi chính, trước
mọi ước lượng, theo yêu cầu đo lại của tác giả", số buổi dự định và đã chạy, mọi buổi hỏng và cả ba khối; sổ buổi nằm trong dữ liệu công bố.

| Kết quả | Câu được viết | Không được viết |
|---|---|---|
| KHỚP, cùng nhãn | "Đo lại trên cùng máy, lúc máy không có người dùng, cho tỉ số khớp trong phạm vi 2 lần và cùng kết luận [nhãn]." Tóm tắt được nhắc một câu, có chữ "cùng máy" | "được xác nhận độc lập"; "đúng trên laptop"; "chính xác hơn" nhờ gộp |
| KHỚP, **khác nhãn** | Nêu **ngay trong tóm tắt** và trong mục riêng: "Đo lại trên cùng máy cho tỉ số khớp trong phạm vi 2 lần, nhưng không ra cùng kết luận: loạt chính [nhãn], loạt lặp lại [nhãn]." Mục riêng in cả hai `ρ` với khoảng, và nói thêm: hai nhãn khác nhau chưa chứng minh hai tỉ số khác nhau | chỉ nói "khớp" mà không nêu hai nhãn; "kết quả được lặp lại"; như các điều cấm ở dòng trên |
| LỆCH, **cùng nhãn** | Nêu **ngay trong tóm tắt** và phần giới hạn: "Đo lại trên cùng máy ra cùng kết luận [nhãn], nhưng độ lớn khác nhau"; in cả hai `ρ`, D và khoảng; **con số** `ρ` của loạt chính chỉ đúng cho tình trạng dùng hằng ngày của những ngày đã đo; liệt kê ba khác biệt ở mục 2, không chọn một làm nguyên nhân | "kết luận chính không lặp lại"; chỉ nói "cùng kết luận" mà giấu chỗ lệch; bỏ loạt nào; gọi loạt nào "đúng hơn"; đo thêm để gỡ |
| LỆCH, khác nhãn | Nêu **ngay trong tóm tắt** và phần giới hạn: tỉ số đổi theo tình trạng hoặc thời điểm đo; in cả hai nhãn, cả hai `ρ`, D và khoảng; kết luận chính chỉ đúng cho tình trạng dùng hằng ngày của những ngày đã đo; liệt kê ba khác biệt ở mục 2, không chọn một làm nguyên nhân | bỏ loạt nào; gọi loạt nào "đúng hơn"; đo thêm để gỡ |
| CHƯA RÕ hoặc KHÔNG ĐỦ ĐỂ SO | "Loạt đo lại không đủ chắc để nói khớp hay lệch", kèm số và hai nhãn | "không thấy khác biệt" như một bằng chứng là giống |

- "Nhãn" là nhãn P:360-368 của cả loạt, không phải của từng khối. Loạt lặp lại mang nhãn INC cũng là khác nhãn; khi đó câu trên viết "loạt lặp lại chưa rõ". Khác nhãn không hiếm: khi `ρ` thật
  của cả hai loạt là 1,25, KHỚP kèm một EQ và một ADV hoặc REV xảy ra với xác suất 0,095 (đuôi nặng) đến 0,254 (sai số chuẩn) (`06_reviews/review_protocol_rep_round1.md`, L1).
- Nhãn chính là INC hoặc KHÔNG ĐỦ DỮ LIỆU: vẫn là R-D. Loạt lặp lại, dù rõ tới đâu, không cứu được nó; nó chỉ được ghi vào hồ sơ.
- **Thứ tự tính**: không tính ước lượng nào của cả hai loạt cho tới khi loạt lặp lại đã dừng hoặc khung giờ đã hết, và `compute_replication.py` đã được duyệt. Rồi chạy
  `compute_metrics.py` một lần, sau đó `compute_replication.py` một lần. Nếu loạt lặp lại không chạy được buổi nào, loạt chính được phân tích như cũ và bài ghi một câu: có dự định, không chạy, vì sao.

## 5. Worker phải làm gì (mã mới; không đụng file nào đã khoá)

Tất cả nằm trong `02_experiments/replication/`, chỉ dùng thư viện chuẩn, không viết liền tên thư mục cách đo cũ (dùng `L.old_method_dirname()`).

1. **`rep_session.py`**: một buổi. Đặt `sys.dont_write_bytecode`, nạp `h02n1_lib` và `03_session.py` nguyên bản, thay đúng các tên dưới đây trong bộ nhớ, rồi gọi `session()`.

| Tên trong `h02n1_lib` | Thay bằng |
|---|---|
| `staging_root` | `~/.h02n1_rep_staging` (sổ buổi riêng, thư mục tạm riêng) |
| `lock_path` | giữ file khoá của loạt chính, `~/.h02n1_staging/lock`: một phép đo mỗi lúc, và `compute_metrics.py` thấy được |
| `raw_dir` | `02_experiments/raw_rep/` |
| `ic_gate` | hàm gốc, chạy với `raw_dir` gốc |
| `ledger_summary` | hàm gốc; khi sổ **chưa có dòng `STARTED` nào** thì `next_k = 101` (sổ đã có dòng `REFUSED` vẫn là 101) |
| `stop_reason`, `cadence_problem` | luật mục 1: 18 buổi, khung giờ, 10 phút, hai buổi liền dưới 8 |
| `MAX_SESSIONS`, `TARGET_COMPLETE` | 118 và 18; chỉ để dòng in ra khỏi sai |
| `printed_commit_lines` | như gốc, với `raw_rep/` |

   Thứ tự bắt buộc: thay tên; `L.recover("mac")` để đóng gói buổi bị ngắt; rồi mới kiểm R1, R4-R10 và R12 ở mục 6 (R2, R3 nằm trong pre-flight cũ; R11 worker chạy một lần
   trước chuỗi; R13 chạy sau chuỗi); rồi `session()`. Một dòng không đạt thì ghi `REFUSED` vào sổ của loạt này và không đo: R1 và R12 là loại điều kiện, các dòng kia là loại phương pháp. `H02N1_STARTED_BY` = `replication series, unattended`.
2. **`rep_chain.py`**: tự giữ máy thức suốt chuỗi kể cả lúc nghỉ (`L.keep_awake_start()`); mỗi buổi là một tiến trình `rep_session.py` mới, trong nhóm tiến trình riêng;
   xét mã thoát và các dòng sổ mới để xử theo bảng mục 1. Log ghi ngoài repo, vào `~/.h02n1_rep_staging/run_logs/` (P:685); chỉ chép vào `replication/run_logs/` một lần, khi loạt đã kết thúc, vì
   R7 quét thư mục đó. Không gọi git để ghi. Chỉ khởi chạy sau khi tiến trình của buổi chính cuối đã thoát và R1 đạt, bằng lệnh chạy nền, không có `&` ở cuối.
3. **`compute_replication.py`**: nạp `compute_metrics.py` làm thư viện; từ chối khi file khoá còn sống, khi một trong hai loạt chưa dừng, khi chưa có `metrics.json`, hay khi có
   buổi trong sổ mà không có thư mục; ghi `03_derived/metrics_replication.json`, không ghi đè. Không chép số của loạt chính bằng tay.
4. **`test_replication.py`**: dữ liệu bịa và con giả, không đo. Phải chứng minh: sổ, `raw/` và thư mục tạm của loạt chính không đổi một byte; từng dòng của bảng sự cố; từng biên
   của bảng mục 3; ranh 18 buổi, 10 phút, 60 phút (R12), 70 phút, 18:00 và 22:30; một buổi bị ngắt rồi R8 không đạt vẫn được đóng gói; sổ chỉ có dòng `REFUSED` thì buổi đầu là 101; `ρ` của hàm dùng lại trùng `compute_metrics.py`.
5. **`raw_rep/.gitignore`** một dòng `!*.jsonl`, commit trước buổi đầu; **`REP_SHA256.txt`**: mã băm bốn file trên và của bản bổ sung này.

| Script | Dự kiến | Căn cứ | Giới hạn cứng |
|---|---|---|---|
| `rep_session.py` | 35,6 phút | buổi chính dài nhất tới nay | đồng hồ canh 68 phút; chuỗi giết ở phút 70 |
| `rep_chain.py` | 13,5 giờ | mục 1 | 24:00 CN 27/12: chuỗi giết buổi con nếu còn, rồi thoát. Theo luật mục 1 thì nó xong trước đó: 22:30 + 70 phút + 10 phút nghỉ + một lần gọi để đóng gói |
| `compute_replication.py` | dưới 5 phút | reviewer đo phần tính dùng lại: 55 giây trên 18 buổi bịa và ba khối (L4) | 15 phút, như `compute_metrics.py` (P:427) |
| `test_replication.py` | dưới 5 phút | GIẢ ĐỊNH, chưa đo: đồng hồ giả, buổi giả khoảng 1 giây | 15 phút |

Hai script cuối tự đặt giới hạn đó: quá giờ thì thoát với mã lỗi và không để lại file kết quả nào. Quá 5 phút thì chạy nền.

Reviewer đọc mã trước buổi đầu (`review_code_rep_round<N>.md`). Dữ liệu `raw_rep/` được commit khi chuỗi đã dừng, không commit giữa chuỗi; tới lúc đó có hai bản trên máy.
**Kiểm `raw_rep/` bằng R13**, trước khi commit và lần nữa trước khi phân tích; sau commit thì `04_verify_raw.py --committed` như gốc. Không dùng `04_verify_raw.py <thư mục raw_rep>`: trên Mac này
nó so với sổ của loạt chính nên in `RAW FAIL ... no STARTED line` cho cả thư mục tốt.
User chỉ cần để máy **mở nắp và cắm sạc**.

## 6. Kiểm trước khi chạy

Chạy từ gốc repo. Cột cuối là kết quả thật ngày 25/12, lệnh lấy nguyên văn từ bảng này.

| # | Lệnh | Phải thấy | Hôm nay |
|---|---|---|---|
| R1 | `python3 -B -c "import sys,time;sys.path.insert(0,'research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts');import h02n1_lib as L;print(L.ledger_summary('mac')['n_complete'],L.stop_reason('mac',time.time_ns()))"` | có chữ `stop rule:` | `4 None`: chưa đạt, đúng, còn hai buổi |
| R2 | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --scripts` | `SCRIPTS OK 7/7` | đạt |
| R3 | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts/04_verify_raw.py --go` | bắt đầu bằng `GO OK mac`, kết thúc bằng `ic=ic_mac_20261224T115612Z` | đạt |
| R4 | `git status --short -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/rep_session.py research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/rep_chain.py research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/compute_replication.py` | không dòng nào | chạy được; chưa có file nên chưa có nghĩa |
| R5 | `git check-ignore research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw_rep/x/trials.jsonl` | không dòng nào, mã thoát 1 | in đường dẫn, mã 0: chưa đạt, đúng, chưa có `raw_rep/.gitignore`. Trên bản clone nháp có file đó: đạt |
| R6 | `git check-attr text -- research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw_rep/x` | kết thúc bằng `text: unset` | đạt |
| R7 | `grep -rn "h02_cross_hardware_latency" research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication` | không dòng nào, mã thoát 1 | mã 2, chưa có thư mục. Trên bản clone nháp có thư mục: đạt |
| R8 | `sw_vers -buildVersion` | `24G720` | đạt |
| R9 | `python3 --version` | `Python 3.15.3` | đạt |
| R10 | `shasum -a 256 -c research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/REP_SHA256.txt` | mọi dòng `OK`, mã thoát 0 | chưa chạy được: file chưa có. Đường dẫn trong file viết từ gốc repo |
| R11 | `python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/test_replication.py` | dòng cuối `REP TEST OK` | chưa chạy được: file chưa có |
| R12 | `python3 -B -c "import sys,time;sys.path.insert(0,'research_projects/h02n1_paired_benchmarking_laptops/02_experiments/scripts');import h02n1_lib as L;print((time.time_ns()-L.ledger_summary('mac')['last_end_epoch_ns'])//(60*L.SEC))"` | một số từ 60 trở lên: số phút từ khi buổi chính cuối kết thúc | `262`: đạt; phải kiểm lại sau buổi chính cuối |
| R13 | `python3 -B -c "import sys,os,importlib.util as u;p='research_projects/h02n1_paired_benchmarking_laptops/02_experiments/';sys.path.insert(0,p+'scripts');s=u.spec_from_file_location('v',p+'scripts/04_verify_raw.py');v=u.module_from_spec(s);s.loader.exec_module(v);v.L.staging_root=lambda:os.path.expanduser('~/.h02n1_rep_staging');v.L.raw_dir=lambda:p+'raw_rep';sys.exit(v.cmd_verify([]))"` | sau khi chuỗi dừng: mỗi buổi một dòng `RAW OK`, không dòng `RAW FAIL`, mã thoát 0 | `RAW: no folders under raw/`: chưa có buổi. Trên bản clone nháp có ba buổi giả: ba dòng `RAW OK`; sửa một file thì `RAW FAIL`, mã 1 |

Sau bảng này, mỗi buổi vẫn tự chạy trọn pre-flight cũ của `03_session.py`. Tôi đã thử cách thay tên ở mục 5 bằng mã nháp, thư mục tạm ở chỗ khác: pre-flight cũ đạt hết, kể
cả một lần smoke test thật (không tính, ngoài mọi buổi đo); số buổi kế tiếp là 101; một buổi giả bị ngắt được đóng gói vào `raw_rep` và qua `verify_folder`; sổ, `raw/` và thư mục
tạm của loạt chính không đổi. Riêng `lock_path`, `printed_commit_lines` và cả chuỗi 18 buổi thì chưa thử.

## 7. Chưa xác minh

- Máy có ngủ, khoá màn hình hay tự khởi động lại trong đêm hay không, và khoá màn hình có đổi cách cấp nhân hay không.
- Nghỉ 10 phút có đủ cho máy nguội hay không. Không phép tính nào ở đây tách được ảnh hưởng này khỏi việc máy để không.
- Mô phỏng giả định sai số chuẩn hoặc đuôi nặng (t4), hai cách bố trí độc lập nhau, như mô phỏng của loạt chính; phân phối thật chưa ai biết.

## 8. Thay đổi cho vòng 2

Trả lời `06_reviews/review_protocol_rep_round1.md`. Không con số thiết kế nào đổi (18 buổi, 10 phút, khung giờ, ngưỡng, hạt giống, mô phỏng). Phép thử chạy trên bản clone nháp, với buổi giả và smoke test giả:
không đo gì, không đụng sổ hay thư mục tạm của loạt chính.

| Mã | Chữ cũ | Chữ mới | Đã kiểm thế nào |
|---|---|---|---|
| L1 | mục 4: câu chọn theo KHỚP / LỆCH | câu chọn theo KHỚP / LỆCH **và** cùng nhãn / khác nhãn, cho cả tóm tắt lẫn mục riêng; CHƯA RÕ in cả hai nhãn; mục 3 ghi nhãn lấy từ hạt giống nào, vì nay nhãn quyết định câu | đọc lại: mọi cặp (kết quả, nhãn) rơi vào đúng một dòng |
| L2 | mục 5: kiểm R rồi mới gọi `session()`, nơi đóng gói nằm bên trong | `L.recover("mac")` chạy trước mọi dòng R và mọi luật dừng; dòng "Bị ngắt" ở mục 1 theo đó | buổi 102 bị giết, rồi `sw_vers` giả báo `24H350`. Thứ tự cũ: 102 nằm lại, `raw_rep/` chỉ có 101. Thứ tự mới: `packaged`, PARTIAL, `raw copy ok`, rồi mới `REFUSED (method): R8` |
| L3 | mục 5: "sổ trống thì `next_k = 101`" | "chưa có dòng `STARTED` nào thì `next_k = 101`" | một lần REFUSED rồi một buổi. Chữ cũ: `Session 1 of at most 118`. Chữ mới: `Session 101 of at most 118` |
| L4 | thiếu số cho ba script; không nói gì về buổi quá 70 phút | bảng thời gian ở mục 5; hai dòng mới trong bảng sự cố | buổi giả bị treo, có tiến trình con: giết theo nhóm thì con chết theo, lần gọi sau đóng gói PARTIAL rồi chạy buổi 103 (trần rút xuống 8 giây để thử) |
| Ghi nhận 1 | không nói kiểm `raw_rep/` bằng gì | R13 | lệnh cũ in `RAW FAIL` cho ba thư mục tốt; R13 in `RAW OK` cho cả ba, và `RAW FAIL` khi một file bị sửa |
| Ghi nhận 2 | luật 60 phút không có trong bảng R | R12; ranh trong `test_replication.py`; chỉ khởi chạy chuỗi sau buổi chính cuối | chạy trên repo thật: `262` |
| Ghi nhận 3 | log ghi vào `replication/run_logs/` trong lúc đo | ghi ngoài repo, chép vào một lần khi loạt đã kết thúc | thư mục `run_logs/` trong thư mục tạm không làm phiền `recover` |
| Ghi nhận 4 | đọc dòng cuối của sổ | xét mã thoát và các dòng sổ mới | đọc `03_session.py:246-249`: thoát mã 3, không ghi sổ |

## Phụ lục — Mô phỏng của mục 1 và 3

Mỗi dòng 4 000 cặp loạt giả, B = 1 000 (phân tích thật dùng 10 000); sai số Monte Carlo của một tỉ lệ gần 0,05 là 0,0034. "bận" = 3 trên 6 buổi chính có sai số gấp đôi.

| Buổi lặp lại | Sai số | Tỉ số `ρ` lặp / chính thật | KHỚP | LỆCH | CHƯA RÕ |
|---|---|---|---|---|---|
| 18 | chuẩn | 1,0 | 0,9627 | 0,0330 | 0,0043 |
| 18 | chuẩn | 1,5 | 0,3525 | 0,6312 | 0,0163 |
| 18 | chuẩn | 2,0 | 0,0170 | 0,9805 | 0,0025 |
| 18 | chuẩn | 3,0 | 0,0000 | 1,0000 | 0,0000 |
| 18 | chuẩn, bận | 1,0 | 0,9623 | 0,0310 | 0,0067 |
| 18 | đuôi nặng | 1,0 | 0,8512 | 0,0320 | 0,1168 |
| 18 | đuôi nặng | 1,5 | 0,3185 | 0,4110 | 0,2705 |
| 18 | đuôi nặng | 2,0 | 0,0315 | 0,8652 | 0,1032 |
| 18 | đuôi nặng | 3,0 | 0,0000 | 0,9985 | 0,0015 |
| 18 | đuôi nặng, bận | 1,0 | 0,8153 | 0,0320 | 0,1527 |
| 12 | chuẩn | 1,0 | 0,9597 | 0,0310 | 0,0092 |
| 12 | chuẩn | 1,5 | 0,3865 | 0,5633 | 0,0503 |
| 12 | chuẩn | 2,0 | 0,0198 | 0,9695 | 0,0107 |
| 12 | chuẩn | 3,0 | 0,0000 | 1,0000 | 0,0000 |
| 12 | chuẩn, bận | 1,0 | 0,9510 | 0,0310 | 0,0180 |
| 12 | đuôi nặng | 1,0 | 0,7985 | 0,0272 | 0,1742 |
| 12 | đuôi nặng | 1,5 | 0,2895 | 0,3857 | 0,3247 |
| 12 | đuôi nặng | 2,0 | 0,0315 | 0,8373 | 0,1313 |
| 12 | đuôi nặng | 3,0 | 0,0005 | 0,9962 | 0,0032 |
| 12 | đuôi nặng, bận | 1,0 | 0,7608 | 0,0333 | 0,2060 |
| 6 | chuẩn | 1,0 | 0,8958 | 0,0243 | 0,0800 |
| 6 | chuẩn | 1,5 | 0,3385 | 0,4377 | 0,2238 |
| 6 | chuẩn | 2,0 | 0,0302 | 0,9040 | 0,0658 |
| 6 | chuẩn | 3,0 | 0,0000 | 1,0000 | 0,0000 |
| 6 | chuẩn, bận | 1,0 | 0,8782 | 0,0307 | 0,0910 |
| 6 | đuôi nặng | 1,0 | 0,6145 | 0,0312 | 0,3543 |
| 6 | đuôi nặng | 1,5 | 0,2415 | 0,2805 | 0,4780 |
| 6 | đuôi nặng | 2,0 | 0,0333 | 0,7020 | 0,2647 |
| 6 | đuôi nặng | 3,0 | 0,0008 | 0,9808 | 0,0185 |
| 6 | đuôi nặng, bận | 1,0 | 0,5763 | 0,0335 | 0,3902 |

Script đầy đủ (`python3 rep_sim.py > rep_sim_out.txt`, thư viện chuẩn, khoảng 4 phút trên 10 tiến trình). SHA-256 của script: `5fdd541c6c61fb6d99e1bf903d24fd35a04b265289c18ab65af837d417db27aa`; của đầu ra: `3589e91b32ae39fad24d40906c805f7d9ea654d12032e35f92e1e2203da9a15b`.

```python
import math, random, sys
from multiprocessing import Pool
def pct(v, p):
    k = p * (len(v) - 1); lo = int(k); hi = min(lo + 1, len(v) - 1); return v[lo] + (k - lo) * (v[hi] - v[lo])
def draw(d, r):
    z = r.gauss(0, 1)
    return z if d == "normal" else z / math.sqrt(r.gammavariate(2.0, 2.0) / 4.0)
def series(r, d, n_sess, rho, busy):
    pops = []
    for h in range(n_sess):
        s = 2.0 if busy and h % 2 else 1.0
        pops.append([complex(abs(rho * s * draw(d, r)), abs(s * draw(d, r))) for _ in range(10)])
    return pops
def boots(r, pops, B):
    c = r.choices; out = []
    for _ in range(B):
        t = 0j
        for p in pops: t += sum(c(p, k=9))
        out.append(math.log(t.real / t.imag))
    return out
def block(a):
    seed, d, nrep, ratio, busy, M, B = a
    r = random.Random(seed); n = [0, 0, 0, 0]; lab = [0, 0, 0, 0]
    for _ in range(M):
        m = boots(r, series(r, d, 6, 1.0, busy), B)
        q = boots(r, series(r, d, nrep, ratio, False), B)
        D = sorted(x - y for x, y in zip(q, m)); q.sort()
        lo, hi = pct(D, .0125), pct(D, .9875); el, eh = pct(D, .03), pct(D, .97)
        if lo > 0 or hi < 0: n[1] += 1
        elif el > -math.log(2) and eh < math.log(2): n[0] += 1
        else: n[2] += 1
        n[3] += (el > -math.log(1.5) and eh < math.log(1.5) and not (lo > 0 or hi < 0))
        if pct(q, .03) > -math.log(1.5) and pct(q, .97) < math.log(1.5): lab[1] += 1
        elif pct(q, .0125) > 0: lab[0] += 1
        elif pct(q, .9875) < 0: lab[2] += 1
        else: lab[3] += 1
    return n, lab
if __name__ == "__main__":
    M, B, i = 4000, 1000, 0
    print("rep sessions | errors | main sessions | rho_rep/rho_main | AGREE DISAGREE NOT-RESOLVED | inside 1.5 too || pooled rep label ADV EQ REV INC (rho_rep = ratio)")
    with Pool(10) as pool:
        for nrep in (18, 12, 6):
            for d in ("normal", "t4"):
                for busy in (False, True):
                    for ratio in (1.0, 1.5, 2.0, 3.0):
                        i += 1
                        if busy and ratio != 1.0: continue
                        res = pool.map(block, [(20261226 + i * 1000003 + k, d, nrep, ratio, busy, 100, B) for k in range(M // 100)])
                        n = [sum(x[0][j] for x in res) / M for j in range(4)]; l = [sum(x[1][j] for x in res) / M for j in range(4)]
                        print(nrep, d, "3 of 6 busy x2" if busy else "equal", ratio, "|", *("%.4f" % v for v in n[:3]), "| %.4f ||" % n[3], *("%.4f" % v for v in l), flush=True)
    print("machines", M, "B", B, "max MC s.e. of a rate %.4f" % (0.5 / math.sqrt(M)), "; at 0.05: %.4f" % math.sqrt(.05*.95/M))
```

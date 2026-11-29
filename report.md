## Nội dung chỉnh sửa theo bản LaTeX hiện tại

Các đoạn dưới đây thay thế phần diễn giải ở các mục tương ứng trong bản LaTeX đã gửi; giữ nguyên các bảng, hình và số liệu hiện có. Số bảng trong phần này theo bản LaTeX: Bảng 5 về chi phí tìm kiếm, Bảng 8–9 về ablation. Không bổ sung lại mục kiểm thử riêng, hướng dẫn tái lập hoặc phụ lục đã bỏ.

### 4.3. Khả năng giải và chi phí CNF

Bảng 5 trình bày chi phí tìm kiếm của cấu hình `shortcut/step`. Trên toàn bộ bốn cấu hình và ba lần lặp, **72/72 lượt bộ chính đều SOLVED**. Số bước suy diễn của sáu puzzle lần lượt là 8, 7, 14, 15, 23 và 23, bằng số ô trừ thẻ lật sẵn. Đối chiếu trace cũng cho thấy toàn bộ 1.080 verdict được chấp nhận đều có truy vấn UNSAT với giả thiết đối lập trong lượt phân loại tương ứng. Kết quả xác nhận hệ thống giải tuần tự và tuân thủ no-guess trên bộ dữ liệu đã chạy; không suy rộng thành bảo đảm cho mọi puzzle.

Chi phí CNF khác nhau đáng kể ngay cả khi cùng kích thước lưới: `puzzle_05` và `puzzle_06` đều có 25 biến chính nhưng lần lượt đạt 210 và 7.093 clause. Riêng COUNT_COMPARE `CL_C2` của `puzzle_06` sinh 6.905 clause, chiếm khoảng 97,35% CNF cực đại. `puzzle_06` cũng có số backtrack lớn nhất trong Bảng 5. Các quan sát này cho thấy kích thước lưới chưa đủ mô tả chi phí giải, đồng thời gợi ý cần khảo sát riêng cách mã hóa COUNT_COMPARE ở Mục 4.6; tỷ lệ clause không được hiểu là tỷ lệ thời gian.

### 4.4. So sánh các cấu hình

*Thay phần kết luận sau bảng/hình so sánh bằng các đoạn sau; giữ nguyên số liệu và hình hiện có.*

Trên sáu puzzle và ba lần lặp, shortcut giảm tổng SAT calls **34,1% ở step** và **36,3% ở wave** so với baseline cùng chế độ. Chuỗi verdict và clue mới trùng nhau ở 36/36 cặp đối chiếu. Như vậy, trên bộ dữ liệu này, shortcut giảm truy vấn mà giữ nguyên chuỗi suy luận trong từng chế độ.

Wave giảm số lượt tiết lộ theo nhóm nhưng không bảo đảm giảm SAT calls: với baseline, số calls của `puzzle_05` tăng 246 → 249 và `puzzle_06` tăng 230 → 236. Với shortcut, wave giảm calls ở cả sáu puzzle, song mức giảm ở hai puzzle 5×5 chỉ khoảng 3–4%. Hiệu quả phụ thuộc số ô suy ra được trong mỗi lượt phân loại, không chỉ kích thước lưới.

Về thời gian, shortcut có trung vị thấp hơn baseline ở cả sáu puzzle khi dùng step, nhưng các khoảng dao động có thể giao nhau. Ở wave, `puzzle_01` có ít calls hơn mà trung vị thời gian cao hơn. Vì vậy, kết luận được hỗ trợ rõ nhất là **shortcut giảm số truy vấn trên bộ đã đo**; chưa đủ căn cứ khẳng định mọi cấu hình có ít calls hơn đều nhanh hơn hoặc cải thiện có ý nghĩa thống kê.

### 4.6. Ablation: encoding và chính sách chọn biến

Nhóm chọn **ablation có mục tiêu trên COUNT_COMPARE** vì riêng `CL_C2` đã tạo 97,35% CNF cực đại của `puzzle_06`, nhằm kiểm tra liệu đổi cách mã hóa có giảm chi phí dựng CNF và SAT khi giữ nguyên bài toán hay không.

Đây là khảo sát một trường hợp mã hóa được chọn từ số liệu quan sát, không phải đánh giá toàn bộ các cách dùng biến phụ. Đồng thời thay đổi chính sách chọn biến trong đối chứng 2×2 để phân biệt lợi ích của encoding với ảnh hưởng của heuristic tìm kiếm.

#### 4.6.1. Thiết kế đối chứng

Giữ nguyên sáu puzzle, so sánh hai encoding COUNT_COMPARE (`direct` và bộ đếm ngưỡng có biến phụ `aux`) cùng hai chính sách DPLL (`first` và `frequency`). Các loại clue khác, unit propagation và thứ tự thử True/False được giữ nguyên. Từ lượt `baseline/step`, ghi lại public KB và assumptions, rồi phát lại đúng workload đó cho bốn tổ hợp. Mỗi tổ hợp lặp ba lần, tổng **72 lượt replay**; thứ tự case được xáo bằng seed cố định và mỗi case có timeout 60 giây.

Đo riêng thời gian dựng CNF, thời gian SAT và tổng thời gian replay; loại khởi tạo process và kiểm định khỏi vùng đo. Đây không phải thời gian Auto Solve đầy đủ nên không so trực tiếp với thời gian ở Mục 4.4. Các pha được tổng hợp bằng trung vị riêng, không cộng trung vị các pha để suy ra chính xác trung vị tổng.

Trước khi so hiệu năng, kiểm tra tương đương encoding trên **8.960 phép gán** của chín COUNT_COMPARE thực tế. Kết quả **72/72 replay MATCH** xác nhận mọi SAT/UNSAT khớp tham chiếu; **24/24 phiên Agent thật dùng aux SOLVED** kiểm tra thêm tích hợp. Các phiên bổ sung này không được dùng để ước lượng tăng tốc của toàn ứng dụng.

#### 4.6.2. Tác động của encoding khi giữ nguyên chính sách `first`

*Giữ nguyên Bảng 8; thay phần diễn giải sau bảng bằng nội dung sau.*

Ở `puzzle_06`, đổi direct → aux giảm CNF cực đại **7.093 → 469 clause**, thêm 98 biến phụ; riêng `CL_C2` giảm **6.905 → 241 clause**. Trung vị thời gian dựng CNF giảm **907,23 → 19,46 ms**, SAT giảm **5.465,34 → 192,11 ms**, tổng replay giảm **6.313,63 → 212,27 ms**, tương ứng khoảng **29,74 lần**. Trên workload này, thay encoding giúp giảm cả chi phí dựng CNF lẫn giải SAT khi giữ nguyên chính sách chọn biến.

Lợi ích không đồng đều: ở `puzzle_02`, SAT tăng 2,26 → 3,74 ms và tổng replay của aux hơi cao hơn direct; ở `puzzle_01`, số clause còn tăng 52 → 56. Đối chứng âm `puzzle_05` không có COUNT_COMPARE nên hai cấu hình tạo cùng CNF và có cùng bộ đếm, nhưng thời gian vẫn khác nhau. Do đó, không gán các chênh lệch nhỏ cho encoding hoặc kết luận biến phụ luôn tốt hơn mã hóa trực tiếp.

#### 4.6.3. Tác động của chính sách chọn biến khi giữ nguyên encoding

*Giữ nguyên Bảng 9; thay phần diễn giải và kết luận sau bảng bằng nội dung sau.*

Với direct, chuyển `first → frequency` giảm backtrack **1.302 → 1.062**, nhưng trung vị tổng replay tăng **6.313,63 → 7.072,92 ms**. Với aux, backtrack giảm **15 → 10**, còn trung vị tổng tăng **212,27 → 230,14 ms**, với khoảng dao động giao nhau. Ít backtrack hơn vì vậy không bảo đảm nhanh hơn; thời gian SAT còn gồm propagation và chi phí chọn biến, chưa được profiler tách riêng.

Khi giữ từng chính sách, aux đều giảm mạnh thời gian replay của `puzzle_06`; khi giữ từng encoding, frequency chưa cải thiện trung vị của puzzle này. Đối chứng phân biệt được tác động của **đổi encoding** và **đổi chính sách chọn biến**, nhưng chưa định lượng thời gian riêng của từng backtrack hay coi số clause và backtrack là hai yếu tố độc lập. Số propagation cũng tăng khi dùng aux dù thời gian giảm, nên không dùng riêng bộ đếm đó để so tốc độ giữa các encoding.

**Kết luận ablation:** bộ đếm có biến phụ là hướng cải tiến có triển vọng cho COUNT_COMPARE trên vùng lớn, nhưng kết quả chưa bao phủ các loại clue khác và chưa đồng đều trên puzzle nhỏ. Trong phạm vi đồ án, nhóm **giữ cấu hình hiện tại: mã hóa trực tiếp và chính sách chọn biến `first`**; aux và frequency được giữ ở mức thử nghiệm, không thay mặc định của ứng dụng.

### 4.7. Mức độ hoàn thành và hạn chế

#### 4.7.1. Mức độ hoàn thành trong phạm vi đánh giá

- **Khả năng giải và chi phí CNF:** hệ thống giải được cả sáu puzzle đã chọn ở bốn cấu hình, có bằng chứng no-guess trong trace và ghi đủ các chỉ số đề yêu cầu. Chi phí CNF khác nhau rõ giữa các puzzle cùng kích thước, nên không đánh giá độ khó chỉ bằng số ô.
- **So sánh cấu hình:** shortcut giảm SAT calls và giữ nguyên chuỗi suy luận trong từng chế độ; wave có lợi tùy cấu trúc puzzle. Ít truy vấn hơn chưa bảo đảm thời gian ngắn hơn trong mọi trường hợp.
- **Ablation:** thay riêng COUNT_COMPARE bằng encoding biến phụ giảm mạnh chi phí trên workload lớn của `puzzle_06`; heuristic frequency giảm backtrack nhưng chưa giảm trung vị thời gian của puzzle này. Kết quả hỗ trợ một hướng cải tiến có mục tiêu, chưa đủ để thay toàn bộ encoder hoặc mặc định ứng dụng.

**Kết luận tổng thể:** hệ thống đáp ứng phạm vi thực nghiệm của đề trên bộ puzzle đã chọn và phân biệt được tình huống STUCK với input INVALID. Nhóm giữ mã hóa trực tiếp và chính sách `first` cho bản nộp; các kết quả hiệu năng chỉ áp dụng cho dữ liệu và điều kiện đã đo. Engine kiểm tra schema, tính đúng clue và duy nhất nghiệm khi nạp; khả năng giải tuần tự được kiểm bổ sung bằng `--check` hoặc thực nghiệm, nên STUCK trên một puzzle duy nhất nghiệm vẫn phù hợp nguyên tắc không đoán.

#### 4.7.2. Hạn chế còn lại và hướng phát triển

1. **Độ đại diện của dữ liệu:** chỉ có sáu puzzle tự biên soạn, hai puzzle mỗi cỡ; chưa đủ để suy rộng khả năng giải hoặc hiệu năng sang mọi puzzle cùng kích thước.
2. **Phạm vi encoding:** ablation chỉ thay COUNT_COMPARE, chưa đánh giá biến phụ cho EXACTLY, AT_LEAST, AT_MOST hoặc PARITY, cũng chưa xác định ngưỡng chọn direct/aux.
3. **Phân rã chi phí:** đã tách dựng CNF và SAT, nhưng chưa đo riêng thời gian propagation, chọn biến và quay lui. DPLL hiện chưa dùng watched literals hay học clause.
4. **Phép đo thời gian:** chỉ lặp ba lần và không kiểm soát tải nền. Bộ chạy chính và replay có vùng đo khác nhau; đối chứng âm còn có dao động nên không quy mọi chênh lệch nhỏ cho thuật toán hoặc tuyên bố ý nghĩa thống kê.
5. **Tình huống lỗi:** đã quan sát STUCK và việc từ chối puzzle nhiều nghiệm/clue sai; ERROR, INCONSISTENT và TIMEOUT chưa xuất hiện trong bộ thực nghiệm, nên chưa có đánh giá đầy đủ các nhánh này.

Sau đồ án, ưu tiên mở rộng dữ liệu và số lần lặp, đánh giá encoding biến phụ cho các nhóm ràng buộc khác và đo ngưỡng lựa chọn direct/aux trên pipeline đầy đủ. Các hướng tái sử dụng KB, watched literals và heuristic ít tốn chi phí hơn cần được đo riêng trước khi cân nhắc thay đổi cấu hình.

### Kết quả chi tiết và khả năng tái lập

Dữ liệu của lần chạy báo cáo được lưu trực tiếp trong `experiments/report_2026-11-26/main/` (72 lượt bộ chính) và `experiments/report_2026-11-26/failures/` (48 lượt bộ bổ sung). Mỗi thư mục gồm `results.csv`, `summary.json`, `manifest.json` và `traces/`; runner không tạo thêm thư mục con `run-*`. Các tệp `audit.json`, `pytest.txt` và các bảng tổng hợp của đợt đo này nằm trong `experiments/report_2026-11-26/`.

Dữ liệu ablation được lưu riêng tại `experiments/ablation_2026-11-27/`, gồm `results.csv` của 72 lượt replay, `manifest.json`, các tệp `*_workload.json`, `projection_checks.json`, `live_auxiliary_checks.json`, `audit.json`, `pytest.txt` và các bảng tổng hợp, trong đó `full_table.md` giữ số liệu của đủ 24 tổ hợp puzzle/cấu hình. Các tệp này lưu kết quả kiểm tra tương đương, kiểm tra tích hợp và khối lượng truy vấn tham chiếu, tách biệt với kết quả Auto Solve của bộ chính.

Gói nộp kèm mã nguồn, puzzle, các tệp dữ liệu trên và các script `tools/analyze_report_experiments.py`, `tools/run_ablation.py`, `tools/summarize_ablation.py`, `tools/plot_report_experiments.py` để kiểm tra và tái lập theo hướng dẫn chạy của báo cáo. Khi tái lập, đối chiếu SHA-256 của input và mã nguồn trong manifest, giữ nguyên cấu hình và định nghĩa chỉ số; thời gian chạy có thể thay đổi theo máy và tải hệ thống.

<!--
## 4. Kết quả thực nghiệm và tự đánh giá

### 4.1. Mục tiêu và bộ dữ liệu

Thực nghiệm trả lời ba câu hỏi: (1) hệ thống hiện tại giải được các puzzle được chọn và xử lý đúng các ca không giải được hay không; (2) model shortcut và chế độ wave thay đổi số truy vấn và thời gian như thế nào; (3) giới hạn nào được quan sát trên bộ dữ liệu này. Thiết kế đáp ứng §4.5 của đề: nhiều puzzle 3×3 và 4×4, bổ sung 5×5 để khảo sát tải lớn hơn, dùng cùng bộ puzzle cho mọi cấu hình, giữ lại thất bại và timeout nếu phát sinh.

Bộ chính gồm sáu puzzle tự biên soạn trong `data/puzzles/`, hai puzzle cho mỗi kích thước. Chúng không được chọn ngẫu nhiên và đã được thiết kế để giải tuần tự được; vì vậy, tỷ lệ giải thành công trên bộ này không phải ước lượng tỷ lệ thành công trên mọi puzzle Griductive.

**Bảng 3. Quy mô và thông tin ban đầu của bộ puzzle chính.**

| Puzzle | Cỡ | Lật sẵn | Tổng clue | FACT | FLAVOR |
| --- | --- | --- | --- | --- | --- |
| puzzle_01 | 3×3 | 1 | 9 | 1 | 1 |
| puzzle_02 | 3×3 | 2 | 9 | 1 | 1 |
| puzzle_03 | 4×4 | 2 | 16 | 1 | 1 |
| puzzle_04 | 4×4 | 1 | 16 | 1 | 1 |
| puzzle_05 | 5×5 | 2 | 25 | 1 | 0 |
| puzzle_06 | 5×5 | 2 | 25 | 1 | 1 |

Toàn bộ 100 clue gồm FACT 6, SAME 11, DIFFERENT 11, EXACTLY 28, AT_LEAST 11, AT_MOST 7, PARITY 12, COUNT_COMPARE 9 và FLAVOR 5. Như vậy, bộ dữ liệu bao phủ sáu loại bắt buộc và hai extension; riêng `puzzle_06` chứa đủ tám loại logic cùng FLAVOR. FACT chiếm 6%, FLAVOR chiếm 5%; hai tỷ lệ này mô tả thành phần, không đo độ khó suy luận. Các tham chiếu vùng gồm EXPLICIT 45, ROW 14, NEIGHBORS 10, COLUMN 7; đây là **76 lần xuất hiện vùng**, không phải 76 clue, vì COUNT_COMPARE có hai vùng.

Bốn ca kiểm tra bổ sung được chạy riêng: puzzle duy nhất nghiệm nhưng không giải tuần tự được, puzzle nhiều nghiệm, và hai case lỗi dùng để demo GUI. Không gộp chúng vào tỷ lệ SOLVED của bộ chính; kết quả được trình bày ở Mục 4.5.

### 4.2. Thiết lập và cách đo

Lần chạy báo cáo ngày **26/11/2026**, trên mã nguồn commit `1d8b928ef3e366d2d9ee48bf66f86e0040716459`: Windows 11 build 26200, Python 3.13.13 64-bit, Intel Core i5-12450HX, RAM vật lý do hệ điều hành báo cáo khoảng 15,71 GiB. Đây là máy làm việc thông thường, không cách ly tải nền; các chênh lệch thời gian nhỏ cần được xem thận trọng.

Mỗi bộ chạy đủ bốn cấu hình `baseline/step`, `shortcut/step`, `baseline/wave`, `shortcut/wave`, mỗi cấu hình lặp ba lần trên cùng danh sách puzzle. Mỗi case chạy trong process riêng, timeout **60 giây cho toàn case**, bao gồm khởi tạo và kiểm định. Tổng cộng có **72 lượt bộ chính** và **48 lượt bộ kiểm tra bổ sung**. SHA-256 của input và mã nguồn được lưu trong manifest và đối chiếu sau chạy.

- **Baseline và shortcut:** cùng encoder, cùng DPLL và cùng chính sách chọn ô. Shortcut dùng model của KB nhất quán để bỏ truy vấn giả thiết đã biết SAT, nhưng vẫn cần UNSAT của giả thiết đối lập để chứng minh verdict. Cấu hình này áp dụng ở cả Agent và verifier, nên kết quả so sánh là tác động kết hợp ở hai bên.
- **Step và wave:** step dừng ở verdict bị ép đầu tiên rồi cập nhật trạng thái; wave phân lớp toàn bộ ô chưa lật trên cùng public KB và gửi từng verdict bị ép đến Engine. Verifier vẫn kiểm tra riêng từng verdict. “Wave” không phải số lần dựng KB của toàn hệ thống.
- **Biến và clause:** báo cáo cực đại trên các public KB, gồm cả KB cuối. Biến phụ bằng 0 trong bộ chạy này vì encoder hiện tại dùng mã hóa trực tiếp. Clause không bao gồm giả thiết tạm thời của SAT query.
- **SAT calls và thống kê tìm kiếm:** cộng các truy vấn gameplay đã hoàn tất của Agent và verifier; decisions, propagations, backtracks là tổng các bộ đếm của những truy vấn đó. Kiểm định duy nhất nghiệm dùng solver riêng và bị loại khỏi các bộ đếm gameplay.
- **Steps / waves:** steps là số verdict được chấp nhận, không tính thẻ lật sẵn; wave là số lượt có verdict được chấp nhận. Lượt tìm kiếm cuối không suy ra gì khi STUCK không phải một reveal wave.
- **Thời gian:** dùng `solve_runtime_ms`, tính trong `Controller.run()`, gồm suy luận, kiểm chứng và chi phí ghi nhận/chuyển số liệu của bộ đo; không phải thời gian DPLL thuần. Nó loại khởi tạo process và kiểm định trước chơi. `runtime_ms` và `validation_ms` vẫn được giữ ở CSV để kiểm tra chi phí toàn case.

Với mỗi puzzle/cấu hình, các bộ đếm và outcome đều giống nhau giữa ba lần lặp; các bảng số đếm vì thế ghi một giá trị đại diện, không cộng ba lần chạy thành một lượt giải. Thời gian ghi **trung vị [min–max] của ba lượt**, đơn vị ms. Min–max không phải khoảng tin cậy thống kê.

### 4.3. Khả năng giải và chi phí CNF

**Bảng 4. Chi phí tìm kiếm ở `shortcut/step` (mỗi lượt giải).**

| Puzzle | Biến chính/phụ | Clause tối đa | Decisions | Propagations | Backtracks | Steps | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| puzzle_01 | 9/0 | 52 | 22 | 232 | 13 | 8 | SOLVED |
| puzzle_02 | 9/0 | 86 | 0 | 222 | 0 | 7 | SOLVED |
| puzzle_03 | 16/0 | 332 | 39 | 886 | 0 | 14 | SOLVED |
| puzzle_04 | 16/0 | 351 | 166 | 1073 | 28 | 15 | SOLVED |
| puzzle_05 | 25/0 | 210 | 229 | 2275 | 0 | 23 | SOLVED |
| puzzle_06 | 25/0 | 7093 | 1153 | 3154 | 903 | 23 | SOLVED |

Tất cả **72/72 lượt bộ chính đều SOLVED**, không có STUCK, INVALID, ERROR, INCONSISTENT hoặc TIMEOUT trong bộ này. Số verdict lần lượt bằng số ô trừ thẻ lật sẵn: 8, 7, 14, 15, 23, 23; vì vậy, các thẻ ban đầu không bị tính nhầm thành bước suy diễn.

Đối chiếu trace cho thấy cả **1.080 verdict** được chấp nhận trong 72 lượt đều có truy vấn UNSAT với giả thiết đối lập trong lượt phân loại tương ứng. Đây là bằng chứng thực nghiệm về hành vi no-guess trên các lượt đã chạy; không phải chứng minh đúng đắn cho mọi đầu vào của encoder và DPLL. Kết quả kiểm thử độc lập được nêu ở Mục 4.7.

`puzzle_05` và `puzzle_06` cùng có 25 biến chính nhưng KB đạt lần lượt 210 và 7.093 clause. Đếm riêng CNF từng clue cho thấy COUNT_COMPARE `CL_C2` của `puzzle_06` sinh **6.905 clause**, khoảng **97,35%** số clause của KB cực đại. Đây là phép đo quy mô encoding, không có nghĩa clue đó chiếm 97,35% thời gian. `puzzle_06` đồng thời có nhiều backtrack nhất ở cấu hình này (903). Mục 4.6 bổ sung đối chứng encoding và chính sách chọn biến để kiểm tra hai hướng tác động này.

### 4.4. So sánh các cấu hình

**Bảng 5. Tổng SAT calls mỗi lượt giải và số reveal wave.** Số bước của step đã có ở Bảng 4; số wave giống nhau giữa baseline và shortcut.

| Puzzle | baseline/step | shortcut/step | baseline/wave | shortcut/wave | Wave |
| --- | --- | --- | --- | --- | --- |
| puzzle_01 | 44 | 36 | 38 | 30 | 2 |
| puzzle_02 | 50 | 34 | 37 | 25 | 2 |
| puzzle_03 | 114 | 76 | 89 | 58 | 3 |
| puzzle_04 | 158 | 102 | 84 | 59 | 3 |
| puzzle_05 | 246 | 158 | 249 | 151 | 6 |
| puzzle_06 | 230 | 149 | 236 | 144 | 7 |

Trên sáu puzzle × ba lần lặp, tổng SAT calls của step giảm từ **2.526 xuống 1.665 (34,1%)** khi bật shortcut; ở wave giảm từ **2.199 xuống 1.401 (36,3%)**. Chuỗi `(ô, verdict, clue mới)` của baseline và shortcut trùng nhau ở **36/36 cặp** cùng puzzle, chế độ và lần lặp. Trong phạm vi bộ dữ liệu này, shortcut giảm số truy vấn mà giữ nguyên chuỗi suy luận trong từng chế độ; kết quả này không khẳng định step và wave có cùng thứ tự verdict.

![Mức giảm phần trăm SAT calls khi bật shortcut ở chế độ step và wave, trên sáu puzzle](docs/figures/sat_calls_shortcut_reduction.png)

**Hình 1. Mức giảm SAT calls khi bật shortcut, so với baseline cùng chế độ.** Mỗi puzzle có hai cột cho step và wave; đường mốc 0% tương ứng không giảm. Giá trị dương được tính bằng `100 × (calls_baseline − calls_shortcut) / calls_baseline`. Số đếm giống nhau ở ba lần lặp nên không có thanh dao động. Hình giúp so sánh hiệu quả tương đối giữa các puzzle; Bảng 5 giữ số truy vấn tuyệt đối để tra cứu. Hai cột trong hình so sánh shortcut với baseline, không phải so sánh wave với step.

Wave không bảo đảm giảm SAT calls: với baseline, `puzzle_05` tăng từ 246 lên 249 và `puzzle_06` từ 230 lên 236. Với shortcut, wave giảm 16,7–42,2% calls trên bốn puzzle 3×3/4×4, nhưng chỉ 4,4% và 3,4% ở hai puzzle 5×5.

Trace tách được vai trò Agent/verifier: ở `puzzle_04`, shortcut/step dùng 72 + 30 calls, shortcut/wave dùng 29 + 30; ở `puzzle_05`, hai tổng tương ứng là 112 + 46 và 105 + 46. Bộ đếm verifier không đổi giữa step và wave cho cả sáu puzzle khi cố định biến thể. Vì wave phân lớp cả các ô còn UNKNOWN, ít reveal wave hơn không tất yếu dẫn đến ít SAT calls hơn. Các số liệu này giải thích khác biệt trên bộ đang xét, không đủ để kết luận chung rằng wave hiệu quả hay kém hiệu quả với mọi puzzle 5×5.

![Thời gian giải bốn cấu hình theo puzzle, với trung vị và min–max trên trục log](docs/figures/solve_runtime_comparison.png)

**Hình 2. Thời gian giải theo cấu hình.** Mỗi điểm là trung vị, thanh ngang là min–max của ba lần lặp; các cấu hình được tách nhẹ theo chiều dọc trong từng puzzle để dễ đọc. Trục thời gian dùng thang log để thể hiện đồng thời các giá trị từ vài ms đến vài giây; khoảng cách trên trục biểu thị tỷ số, không phải chênh lệch ms tuyến tính. Thanh min–max không phải khoảng tin cậy. Bảng thời gian đầy đủ được chuyển xuống Bảng A.1 để tra cứu khi cần.

Ở step, trung vị thời gian của shortcut thấp hơn baseline trên cả sáu puzzle. Tuy nhiên, nhiều khoảng min–max giao nhau; ba lần lặp và máy không cách ly tải nền chưa đủ để khẳng định cải thiện có ý nghĩa thống kê. Ở wave, `puzzle_01` là ví dụ ít calls hơn nhưng trung vị chậm hơn (30 so với 38 calls; 11,4 so với 7,1 ms). Với `puzzle_06`, baseline/wave và shortcut/wave gần nhau về trung vị (5.434,7 và 5.407,7 ms) dù số calls khác nhau đáng kể. Do đó, kết luận chắc hơn của phép so sánh là **giảm số truy vấn**, không phải luôn giảm thời gian theo cùng tỷ lệ.

`puzzle_06` tốn khoảng **4,68 giây** ở shortcut/step, trong khi `puzzle_05` cùng cỡ tốn khoảng **66,8 ms**, chênh gần 70 lần. Điều này cho thấy kích thước lưới chưa đủ mô tả chi phí của các puzzle đã chọn. Đây là quan sát của lượt chạy chính ngày 26/11; đối chứng ngày 27/11 ở Mục 4.6 khảo sát thêm tác động của encoding và chính sách chọn biến, trên một workload riêng.

### 4.5. Ca không giải được và đầu vào bị từ chối

**Bảng 6. Bộ kiểm tra bổ sung ở `shortcut/step`.** Các số đếm giống nhau giữa ba lần lặp; mọi cấu hình đều cho cùng loại outcome trên từng case.

| Case | Kết quả | Clause public tối đa | SAT calls gameplay | Trạng thái cuối | Diễn giải |
| --- | --- | --- | --- | --- | --- |
| `puzzle_07_unsolvable` | STUCK | 1 | 9 | 1/9 ô đã lật; 0 verdict mới | Toàn bộ clue có duy nhất nghiệm, nhưng public KB ban đầu không ép được ô nào chưa lật |
| `puzzle_08_notunique` | INVALID | 0* | 0* | Chưa nạp | Bộ clue có nhiều nghiệm |
| `demo_error_01_multiple_solutions` | INVALID | 0* | 0* | Chưa nạp | Bản demo của tình huống nhiều nghiệm |
| `demo_error_02_false_clue` | INVALID | 0* | 0* | Chưa nạp | Clue `CL_A2` sai so với đáp án lưu trong file |

\* Giá trị 0 vì bị từ chối **trước gameplay**, chưa xây public KB để đo. Không được hiểu là puzzle không có CNF, kiểm định không gọi SAT, hoặc nạp file không tốn thời gian. Lý do ngoại lệ và chi phí kiểm định nằm trong CSV/trace.

Bộ bổ sung có **12 lượt STUCK và 36 lượt INVALID**. `puzzle_07_unsolvable` cần 17 calls khi dùng baseline và 9 calls khi dùng shortcut ở cả hai chế độ, nhưng đều dừng mà không đoán. Tình huống này phân biệt **duy nhất nghiệm của toàn bộ clue** với **khả năng giải tuần tự từ public KB**. Engine không dùng clue chưa lật để giúp Agent vượt qua STUCK.

Hai case nhiều nghiệm có cùng nội dung logic, khác ID và vị trí sử dụng; chúng kiểm tra đường dẫn fixture và demo, không phải hai bài toán lỗi độc lập. Không có ERROR, INCONSISTENT hoặc TIMEOUT trong 120 lượt này. Vì thế, thực nghiệm chưa xác nhận hiệu năng dưới timeout hay mức bao phủ mọi kiểu lỗi; không biến việc “không gặp lỗi” thành kết luận các nhánh đó đã được đánh giá đầy đủ.

### 4.6. Ablation: encoding, thời gian SAT và chính sách chọn biến

Nhóm thực hiện **ablation có mục tiêu trên COUNT_COMPARE** vì riêng clue `CL_C2` của `puzzle_06` sinh 6.905/7.093 clause (97,35% CNF cực đại), cho thấy đây là trường hợp cần ưu tiên khảo sát tác động của cách mã hóa.

#### 4.6.1. Thiết kế đối chứng

Ngày **27/11/2026**, thực hiện thí nghiệm 2×2 trên cùng sáu puzzle, mỗi cấu hình lặp ba lần, tổng **72 lượt phát lại**. Hai yếu tố can thiệp là:

- **Encoding:** `direct` là mã hóa hiện tại; `aux` chỉ thay COUNT_COMPARE bằng bộ đếm ngưỡng đơn phân có biến phụ và các mệnh đề so sánh ngưỡng. Các loại clue khác giữ nguyên. Với bộ đếm, `T[i,j]` tương đương “ít nhất j trong i đầu vào là Criminal”; các cổng được ràng buộc hai chiều. Cách này có quy mô đa thức theo số ô mỗi vùng, thay cho liệt kê phép gán trên hợp hai vùng. Không xóa hoặc sửa nghĩa clue.
- **Chọn biến DPLL:** `first` là chính sách hiện tại, chọn biến nhỏ nhất trong clause chưa thỏa đầu tiên; `frequency` chọn biến xuất hiện nhiều nhất trong các clause chưa thỏa, hòa thì lấy ID nhỏ nhất. Unit propagation, thứ tự thử True/False và cơ chế quay lui giữ nguyên. Chính sách áp dụng cho cả biến chính lẫn biến phụ; chưa khảo sát ưu tiên riêng biến chính.

Để không lẫn tác động với thay đổi số query do model shortcut, trước hết ghi lại **các public KB cần dựng và toàn bộ assumptions** từ một lượt Agent `baseline/step` bằng mã hóa trực tiếp. Sau đó phát lại đúng chuỗi này cho bốn cấu hình. Đây là phép đo trên **khối lượng truy vấn cố định**, không phải benchmark thời gian Auto Solve đầy đủ và không so trực tiếp với Hình 2. Outcome `MATCH` nghĩa mọi SAT/UNSAT khớp tham chiếu, không đồng nghĩa một phiên Agent mới vừa SOLVED. `puzzle_06` có 46 lần dựng KB và 230 SAT calls trong mỗi lượt phát lại; cả hai số giữ nguyên ở bốn cấu hình.

Các case chạy lần lượt trong process riêng, timeout 60 giây; thứ tự 24 tổ hợp puzzle/cấu hình được xáo với seed cố định khác nhau ở mỗi lần lặp. Đo riêng tổng thời gian dựng public CNF và tổng thời gian gọi DPLL. Tổng replay gồm thêm điều phối vòng phát lại, không gồm khởi tạo process, kiểm định trước chơi hay ghi kết quả ra file; không phát snapshot IPC sau từng query. KB cuối được dựng ngoài vùng đo thời gian để xác định kích thước CNF. Các giá trị thời gian dưới đây là trung vị ba lần lặp, không phải thời gian của một truy vấn.

**Kiểm tra trước khi so hiệu năng:** đối chiếu encoding mới với semantic evaluator độc lập trên toàn bộ **8.960 phép gán** của các ô được tham chiếu trong chín COUNT_COMPARE thực tế; riêng `CL_C2` có 8.192 phép gán. Với mỗi phép gán biến chính, kiểm tra tồn tại gán biến phụ thỏa CNF khi và chỉ khi clue đúng. Có thêm kiểm thử cả năm toán tử, vùng chồng lấn/trùng nhau và DPLL heuristic so với vét cạn. Kết quả: **72/72 replay MATCH**, số đếm xác định giống nhau qua ba lần lặp; **24/24 phiên Agent thật dùng encoder aux** (6 puzzle × 2 chính sách × step/wave, mỗi tổ hợp một lượt) SOLVED. Những phiên bổ sung này kiểm tra tích hợp, không dùng để suy ra tăng tốc.

#### 4.6.2. Tác động của encoding khi giữ nguyên chính sách `first`

**Bảng 7. Đối chứng direct → aux trên cùng workload.** Clause là cực đại của public KB; số biến phụ thuộc cấu hình aux. Hai cột thời gian tách phần dựng CNF và phần SAT. Tỷ số > 1 nghĩa direct có trung vị tổng replay lớn hơn aux; không dùng tỷ số nhỏ để khẳng định cải thiện có ý nghĩa thống kê.

| Puzzle | Clause direct → aux | Biến phụ aux | Dựng CNF ms: direct → aux | SAT ms: direct → aux | Tỷ số thời gian direct/aux |
| --- | --- | --- | --- | --- | --- |
| puzzle_01 | 52 → 56 | 4 | 1.24 → 0.98 | 1.09 → 0.95 | 1.21× |
| puzzle_02 | 86 → 84 | 12 | 2.72 → 1.61 | 2.26 → 3.74 | 0.93× |
| puzzle_03 | 332 → 261 | 32 | 21.14 → 9.27 | 32.54 → 38.00 | 1.13× |
| puzzle_04 | 351 → 271 | 28 | 11.57 → 5.56 | 44.16 → 41.95 | 1.17× |
| puzzle_05 | 210 → 210 | 0 | 7.79 → 6.54 | 31.82 → 24.67 | 1.29× |
| puzzle_06 | 7093 → 469 | 98 | 907.23 → 19.46 | 5465.34 → 192.11 | 29.74× |

Ở `puzzle_06`, CNF cực đại giảm từ **7.093 xuống 469 clause**, thêm **98 biến phụ**; riêng `CL_C2` giảm từ **6.905 xuống 241 clause**, dùng 76 biến phụ. Giữ `first`, trung vị thời gian dựng CNF giảm **907,23 → 19,46 ms**, thời gian SAT giảm **5.465,34 → 192,11 ms**, tổng replay giảm **6.313,63 → 212,27 ms**, tức khoảng **29,74 lần** trên workload này. Encoding mới vì vậy tác động cả chi phí tạo công thức lẫn chi phí giải, không chỉ giảm một bộ đếm clause. Các trung vị pha được lấy riêng, nên không cộng chúng để suy ra chính xác trung vị tổng.

Hiệu quả không đồng đều: ở `puzzle_02`, thời gian dựng giảm nhưng SAT tăng **2,26 → 3,74 ms**, tỷ số tổng chỉ 0,93×; ở `puzzle_01`, số clause còn tăng 52 → 56. `puzzle_05` không có COUNT_COMPARE nên là **đối chứng âm**: hai cấu hình tạo cùng CNF và có cùng decisions/propagations/backtracks, dù thời gian vẫn dao động và tỷ số trung vị là 1,29×. Không gán chênh lệch đó cho thay đổi encoding; nó nhắc rằng các khác biệt nhỏ trên máy làm việc cần đo lặp nhiều hơn. Các khoảng min–max của đủ 24 tổ hợp được giữ ở `experiments/ablation_2026-11-27/full_table.md`.

#### 4.6.3. Tác động của chính sách chọn biến khi giữ nguyên encoding

**Bảng 8. Đối chứng 2×2 trên `puzzle_06`.** Số calls và public KB giống nhau; trung vị các pha được tính riêng. Khoảng trong cột tổng là min–max ba lượt.

| Encoding | Chọn biến | Dựng CNF (ms) | SAT (ms) | Tổng replay (ms) [min–max] | Decisions | Propagations | Backtracks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| direct | first | 907.23 | 5465.34 | 6313.63 [6255.58–6752.78] | 1765 | 4776 | 1302 |
| direct | frequency | 873.90 | 6197.52 | 7072.92 [6904.67–7326.22] | 1526 | 4567 | 1062 |
| aux | first | 19.46 | 192.11 | 212.27 [201.37–232.74] | 263 | 15253 | 15 |
| aux | frequency | 17.16 | 212.25 | 230.14 [203.99–238.35] | 273 | 15197 | 10 |

Giữ encoding direct, chuyển `first → frequency` giảm backtrack **1.302 → 1.062**, nhưng thời gian SAT tăng **5.465,34 → 6.197,52 ms** và tổng replay tăng **6.313,63 → 7.072,92 ms**. Với aux, backtrack giảm **15 → 10**, nhưng trung vị tổng tăng **212,27 → 230,14 ms**; khoảng dao động còn giao nhau. Như vậy, ít backtrack hơn không bảo đảm nhanh hơn: bộ đếm này không thể đại diện cho chi phí unit propagation và chọn biến. `frequency` quét các clause chưa thỏa để đếm tần suất; chi phí riêng của bước đó chưa được profiler tách tiếp.

Khi cố định mỗi chính sách, thay direct bằng aux đều giảm mạnh tổng replay của `puzzle_06` (29,74× với first, khoảng 30,73× với frequency). Khi cố định encoding, heuristic frequency thử ở đây không cải thiện trung vị. Thí nghiệm vì vậy phân biệt được **tác động của đổi encoding** với **tác động của đổi chính sách chọn biến**, đồng thời tách thời gian dựng CNF khỏi thời gian SAT. Nó chưa phân rã thời gian SAT thành số ms riêng cho từng backtrack, propagation hay việc quét clause; số clause và backtrack vẫn không phải hai biến độc lập được điều khiển trực tiếp.

Số propagation tăng **4.776 → 15.253** khi đổi direct/first sang aux/first, trong khi tổng thời gian giảm mạnh. Biến phụ tạo thêm phép lan truyền nhưng cũng thay đổi cấu trúc và độ dài clause; vì vậy không so riêng số propagation giữa hai encoding như một thước đo tốc độ.

**Kết luận và quyết định của nhóm:** trong phạm vi đồ án này, nhóm **giữ nguyên cấu hình hiện tại: mã hóa trực tiếp và chính sách chọn biến `first`**. Cấu hình này đã giải được bộ puzzle chính thức; lợi ích của biến phụ mới được khảo sát có mục tiêu trên COUNT_COMPARE và chưa đồng đều giữa các puzzle, còn `frequency` chưa cải thiện trung vị thời gian của `puzzle_06`. Kết quả không đủ để kết luận encoding biến phụ tốt hơn nói chung hoặc thay thế toàn bộ encoder. Prototype được giữ làm hướng phát triển sau đồ án: mở rộng đối chứng sang các ràng buộc khác, đo ngưỡng chọn direct/aux và kiểm chứng hiệu năng trên pipeline đầy đủ trước khi cân nhắc đổi mặc định.

### 4.7. Kiểm thử hỗ trợ, mức độ hoàn thành và hạn chế

#### 4.7.1. Bằng chứng kiểm thử

Sau khi bổ sung prototype và ablation, chạy toàn repo bằng `python -m pytest -q -p no:cacheprovider`: **518 test passed**, gồm 22 test mới về encoder biến phụ và heuristic. Log ở `experiments/ablation_2026-11-27/pytest.txt`. Thời gian chạy bộ test không được dùng để đánh giá tốc độ giải puzzle.

Bộ test kiểm tra ngữ nghĩa clue và CNF trên các mẫu gán hữu hạn, SAT/UNSAT và assignment của DPLL, entailment/no-guess, giữ nguyên trạng thái khi verdict bị bác hoặc nạp lỗi, cùng các hành vi GUI. Với heuristic mới, có thêm đối chiếu vét cạn trên các CNF nhỏ và assumptions từng phần. Semantic evaluator không gọi encoder, nhưng kiểm tra khả thỏa CNF vẫn dùng DPLL của nhóm; đây là bằng chứng hỗ trợ, chưa phải chứng minh tổng quát.

Ngoài pytest, ablation kiểm tra riêng **8.960 phép gán** cho chín COUNT_COMPARE thực tế, **72 lượt replay MATCH** và **24 phiên Agent dùng aux SOLVED**. Các phép kiểm này được lưu riêng, không cộng vào số 518 test. Replay xác nhận cùng kết quả trên cùng truy vấn; các phiên Agent thật kiểm tra thêm tích hợp và luồng tiết lộ clue. Bằng chứng giải tuần tự của bộ chính đến từ các lượt SOLVED, không chỉ từ kiểm tra thành phần trong `test_official_dataset.py`.

#### 4.7.2. Mức độ hoàn thành trong phạm vi đánh giá

Hệ thống hiện tại giải được sáu puzzle 3×3/4×4/5×5 đã chọn, ghi đủ các chỉ số đề yêu cầu, đồng thời ghi nhận và phân biệt STUCK với INVALID. Engine kiểm tra schema, tính đúng clue và duy nhất nghiệm khi nạp; khả năng giải tuần tự là thuộc tính bổ sung được kiểm bằng `--check` hoặc thực nghiệm. Một puzzle duy nhất nghiệm vẫn có thể khiến Agent dừng STUCK mà không vi phạm no-guess.

Ablation đã tách thời gian dựng CNF khỏi thời gian SAT và kiểm soát riêng hai thay đổi: encoding COUNT_COMPARE và chính sách chọn biến. Kết quả hỗ trợ việc dùng biến phụ cho trường hợp vùng lớn như `puzzle_06`, đồng thời cho thấy ít backtrack hơn chưa đủ bảo đảm nhanh hơn. Tuy nhiên, **aux và frequency vẫn là các biến thể thử nghiệm**; mặc định CLI/GUI vẫn dùng encoding trực tiếp và chính sách chọn biến cũ. Không xem mức tăng tốc của workload replay là mức tăng tốc đã đạt được của toàn ứng dụng.

#### 4.7.3. Hạn chế còn lại và hướng phát triển

1. **Độ đại diện của dữ liệu.** Chỉ có sáu puzzle tự biên soạn, hai puzzle mỗi cỡ. Lặp lại cùng puzzle không tạo thêm bài toán độc lập; chưa đủ để khẳng định khả năng giải hoặc hiệu năng trên mọi puzzle cùng kích thước.
2. **Phạm vi của encoding mới.** Đã kiểm COUNT_COMPARE trên các trường hợp được chọn, chưa đánh giá encoding biến phụ cho EXACTLY, AT_LEAST, AT_MOST hoặc PARITY. Aux không luôn ít clause hay nhanh hơn trên vùng nhỏ; chưa xác định ngưỡng chọn giữa direct và aux.
3. **Mức phân rã chi phí.** Hai yếu tố đã được can thiệp là encoding và chính sách chọn biến, không phải số clause và số backtrack như hai đại lượng độc lập. Thời gian SAT vẫn gồm propagation, chọn biến và quay lui; chưa có profiler định lượng chi phí riêng của từng thành phần. DPLL chưa dùng watched literals hay học clause.
4. **Giới hạn phép đo thời gian.** Mỗi cấu hình chỉ lặp ba lần và không kiểm soát tải nền. Bộ chạy chính đo controller có ghi nhận IPC; ablation xáo thứ tự và phát lại truy vấn cố định, loại phần này khỏi vùng đo. Hai loại thời gian không thể so trực tiếp. Đối chứng âm `puzzle_05` cũng có chênh lệch thời gian dù CNF và bộ đếm giống nhau, nên không quy mọi khác biệt nhỏ cho thuật toán hay tuyên bố ý nghĩa thống kê.
5. **Mức bao phủ tình huống lỗi.** Các case đã chạy xác nhận hành vi STUCK và từ chối input nhiều nghiệm/clue sai. ERROR, INCONSISTENT và TIMEOUT không xuất hiện trong bộ thực nghiệm này; chưa có đánh giá hiệu năng và phục hồi trên đầy đủ các nhánh đó.

Trong các phát triển sau đồ án, có thể mở rộng bộ puzzle và số lần lặp, đo ngưỡng lựa chọn direct/aux rồi kiểm chứng lại trên pipeline Agent–Engine đầy đủ trước khi cân nhắc đổi cấu hình đã giữ cho bản nộp. Các hướng tiếp theo gồm tái sử dụng KB, watched literals và heuristic có chi phí thấp hơn; hiệu quả cần được đo thay vì suy ra từ số clause hoặc backtrack.

### 4.8. Dữ liệu và cách tái lập

Thực hiện từ thư mục gốc repository, sau khi kích hoạt `.venv`. Các lệnh dưới đây viết trên một dòng để chạy trực tiếp trong PowerShell; không dùng dấu `\` để nối dòng.

**a. Chạy bộ puzzle chính thức**

```powershell
python -m src.verification.experiments --repeats 3 --timeout 60 --output experiments/report_2026-11-26/main
```

Trong đó:

- `--repeats 3`: lặp mỗi cặp puzzle/cấu hình ba lần.
- `--timeout 60`: giới hạn 60 giây cho toàn bộ mỗi case, gồm khởi tạo tiến trình, kiểm định và giải. Mỗi case chạy trong một tiến trình riêng.
- `--output experiments/report_2026-11-26/main`: lưu kết quả bộ chính vào thư mục dùng trong phần 4 của báo cáo. Đây là tham số xuất kết quả; runner không mặc định dùng thư mục này.

Khi không truyền danh sách puzzle, runner lấy sáu file trong `data/puzzles/`. Bốn cấu hình là `baseline/step`, `shortcut/step`, `baseline/wave` và `shortcut/wave`. Tổng số lượt bộ chính là **6 × 4 × 3 = 72**. Hai case demo lỗi không nằm trong danh sách mặc định này.

Số liệu gồm số biến chính/phụ, số clause CNF, SAT calls của Agent và verifier, decisions, propagations, backtracks, số verdict được chấp nhận, số reveal wave, thời gian và outcome. Số biến/clause lấy cực đại trên các public KB, gồm cả KB cuối. Các bộ đếm SAT không tính kiểm định trước chơi. Báo cáo thời gian giải dùng `solve_runtime_ms`; `runtime_ms` gồm cả khởi tạo process và kiểm định, còn `validation_ms` ghi thời gian nạp/kiểm định trong worker.

**b. Chạy các ca không giải được hoặc bị từ chối**

```powershell
python -m src.verification.experiments tests/fixtures/puzzle_07_unsolvable.json tests/fixtures/puzzle_08_notunique.json data/demo_errors/demo_error_01_multiple_solutions.json data/demo_errors/demo_error_02_false_clue.json --repeats 3 --timeout 60 --output experiments/report_2026-11-26/failures
```

Bộ bổ sung có **4 × 4 × 3 = 48 lượt**, lưu riêng để phân biệt STUCK/INVALID với kết quả bộ chính. Runner giữ cả failure và timeout nếu phát sinh, không loại khỏi CSV.

**c. Chạy ablation encoding và chính sách chọn biến**

```powershell
python tools/run_ablation.py
python tools/summarize_ablation.py
```

Script `run_ablation.py` kiểm tra tương đương COUNT_COMPARE bằng biến phụ, ghi public KB/assumptions từ `baseline/step`, rồi phát lại cùng workload cho **direct/aux × first/frequency**. Script hiện đặt sẵn ba lần lặp và timeout 60 giây cho mỗi replay, tổng **6 × 2 × 2 × 3 = 72 lượt**, xuất vào `experiments/ablation_2026-11-27/`; không nhận các tùy chọn `--repeats`, `--timeout`, `--output` như runner chính.

Ablation đo riêng `build_ms`, `sat_ms` và `wall_ms`, kèm clause, biến phụ, số query và các bộ đếm DPLL. `MATCH` nghĩa toàn bộ SAT/UNSAT khớp tham chiếu, không phải một lượt Auto Solve mới. Thời gian replay loại khởi tạo process và kiểm định, không so trực tiếp với thời gian controller của bộ chính. Hai bộ chạy chính/bổ sung có 120 lượt; ablation có 72 lượt riêng, không gộp thành 192 lượt SOLVED. Các phiên Agent dùng aux kiểm tra tích hợp được lưu riêng ở `live_auxiliary_checks.json` trong lần đánh giá; tệp này không do `run_ablation.py` tự sinh.

**d. Tổng hợp số liệu, vẽ hình và kiểm thử**

```powershell
python tools/analyze_report_experiments.py
python tools/plot_report_experiments.py
python -m pytest -q -p no:cacheprovider
```

Chạy lần lượt, tránh chạy test hoặc benchmark khác đồng thời khi đang đo thời gian. Script phân tích đọc cả bộ chính và bộ bổ sung, kiểm hash và đối chiếu trace; script vẽ chỉ đọc CSV đã có. Script vẽ cần Python có `matplotlib`, có thể dùng môi trường riêng. Các script tổng hợp hiện tham chiếu các thư mục cố định nêu trên. Lệnh pytest in kết quả ra terminal, không tự lưu `pytest.txt`; các log pytest trong gói báo cáo là bản ghi đã lưu của những lượt kiểm thử tương ứng.

**e. Các tệp kết quả**

| Bộ dữ liệu | Vị trí | Tệp và mục đích |
| --- | --- | --- |
| Bộ chính | `experiments/report_2026-11-26/main/` | `results.csv`: từng case; `summary.json`: tổng hợp theo cấu hình; `manifest.json`: môi trường, input/source SHA-256, tham số và định nghĩa chỉ số; `traces/`: trace và kết quả của từng case |
| Ca bổ sung | `experiments/report_2026-11-26/failures/` | Cùng cấu trúc bộ chính, giữ cả kết quả STUCK/INVALID và các outcome khác nếu phát sinh |
| Phân tích bộ chính/bổ sung | `experiments/report_2026-11-26/` | `audit.json`: kiểm hash và trace; `table_*.md`: các bảng tổng hợp |
| Ablation | `experiments/ablation_2026-11-27/` | `results.csv`, `manifest.json`, `*_workload.json`, `projection_checks.json`; sau bước tổng hợp có `audit.json`, `summary_all.md`, `factorial_puzzle06.md`, `full_table.md` |
| Biểu đồ | `docs/figures/` | Hình PNG/SVG/PDF và CSV chứa số liệu dùng vẽ |

Runner **không tự tạo `run.log`**. Nếu muốn vừa chạy bộ chính vừa lưu nhật ký console, thay lệnh ở bước a bằng:

```powershell
New-Item -ItemType Directory -Force experiments/report_2026-11-26/main | Out-Null
python -u -m src.verification.experiments --repeats 3 --timeout 60 --output experiments/report_2026-11-26/main 2>&1 | Tee-Object -FilePath experiments/report_2026-11-26/main/run.log
```

Các thư mục ngày 26/11 và 27/11 tương ứng hai đợt đo được trình bày trong phần 4. `experiments/latest` vẫn là thư mục xuất mặc định của runner chính, nhưng không phải nguồn số liệu của bản báo cáo này. Khi tái lập, đối chiếu manifest với mã nguồn/input đã đo; thời gian trên máy khác có thể thay đổi.

### Phụ lục số liệu thời gian của Mục 4

**Bảng A.1. Thời gian giải, ms: trung vị [min–max] của ba lần lặp.** Số liệu chi tiết tương ứng Hình 2, dùng để tra cứu thay vì lặp lại bảng trong phần phân tích chính.

| Puzzle | baseline/step | shortcut/step | baseline/wave | shortcut/wave |
| --- | --- | --- | --- | --- |
| puzzle_01 | 9.3 [8.0–9.3] | 8.0 [7.7–9.4] | 7.1 [6.3–9.7] | 11.4 [7.8–18.2] |
| puzzle_02 | 11.2 [10.0–24.3] | 9.7 [8.8–11.5] | 7.2 [6.7–7.3] | 6.5 [6.0–14.0] |
| puzzle_03 | 63.0 [59.2–86.7] | 48.7 [47.5–55.2] | 38.7 [38.6–44.9] | 31.8 [31.4–34.5] |
| puzzle_04 | 76.8 [76.0–92.5] | 56.1 [49.8–78.0] | 49.6 [44.3–55.8] | 41.2 [40.9–62.6] |
| puzzle_05 | 76.6 [72.6–76.8] | 66.8 [63.3–67.1] | 53.3 [52.8–55.4] | 45.2 [44.7–52.5] |
| puzzle_06 | 6153.2 [6039.2–6238.4] | 4676.0 [4232.5–7035.6] | 5434.7 [5237.7–5499.5] | 5407.7 [5195.8–5708.7] |

---
-->

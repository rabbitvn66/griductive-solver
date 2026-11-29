# Griductive Solver (CSC14003 - Project 2)

No-guess solver cho Griductive: CNF encoding + DPLL SAT solver + Deductive Logic Agent.

## Yêu cầu
- Python 3.11+

## Cài đặt
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Chạy
Trên Windows, nhấp đúp **run_gui.bat** để mở GUI của nhóm bằng Python trong `.venv`.
Tạo môi trường trước nếu chưa có:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.main
```

Luồng mặc định dùng `GameBackendAdapter` với Engine, Logic Agent, verifier và DPLL thật;
`MockBackend` chỉ dùng cho các test giao diện.

```bash
python -m src.main                              # mở GUI (cần PySide6)
python -m src.main data/puzzles/puzzle_01.json  # giải bằng CLI, in kết quả (--mode wave, --trace FILE, --check)
python main.py                                  # tương đương, đúng cấu trúc nộp bài
```

## Test
```bash
pytest
```

## Thực nghiệm

> Số liệu trong báo cáo được đo ở commit `27b898c` (tag `pre-refactor`). Các commit sau đó là refactor thuần, không đổi hành vi; đã đối chiếu 24/24 cấu hình (cnf_clauses, sat_calls, decisions, propagations, backtracks, steps, waves, outcome) với `experiments/report_2026-11-26/main/results.csv`. SHA-256 trong `manifest.json` ứng với mã nguồn lúc chạy nên có thể không khớp mã hiện tại.

Chạy toàn bộ 6 puzzle chính thức bằng cùng bốn cấu hình
(`baseline`/`shortcut` × `step`/`wave`), mỗi cấu hình lặp 3 lần:

```powershell
.\.venv\Scripts\python.exe -m src.verification.experiments --repeats 3 --timeout 60 --output experiments/latest
```

Có thể truyền danh sách file JSON ngay sau tên module để chọn bộ puzzle khác.
Mỗi case chạy trong process riêng; CSV được cập nhật sau từng case và giữ cả
`STUCK`, `INVALID` (ví dụ nhiều nghiệm hoặc clue sai), `ERROR`, `INCONSISTENT`, `TIMEOUT`.
Puzzle hợp lệ phải có đúng một nghiệm theo toàn bộ clue (không dùng status ẩn
để cố định nghiệm). `GameEngine.load` kiểm tra schema, tính đúng của clue và
duy nhất nghiệm trước khi thay đổi trạng thái; CLI, GUI và thực nghiệm đều dùng
luồng này. Solver kiểm định được tiêm riêng, không tính vào Agent hay verifier.
CLI đã kiểm tra nghiệm duy nhất khi nạp puzzle. Với `--check`, CLI báo
`unique=True` sau khi nạp thành công và lấy `sequentially_solvable` từ kết quả
Auto Solve. Giá trị này là `True` nếu kết quả là `SOLVED`, và là `False` với
các kết quả khác.

Bộ chính thức: `puzzle_01`–`02` là 3×3, `03`–`04` là 4×4, `05`–`06` là 5×5.
Mỗi puzzle có tối đa một FLAVOR (0–11,1%); toàn bộ bộ dữ liệu có đủ FACT,
EXACTLY, AT_LEAST, AT_MOST, SAME, DIFFERENT, PARITY, COUNT_COMPARE và FLAVOR.
Mỗi puzzle có đúng một FACT: 11,1% ở 3×3, 6,25% ở 4×4 và 4% ở 5×5;
toàn bộ bộ dữ liệu có 6 FACT trên 100 clue (6%). Các FACT được giảm bớt được
thay bằng quan hệ giữa các ô, parity, đếm chính xác và so sánh số lượng.
Riêng `puzzle_06` có đủ cả chín loại. Hai puzzle lỗi cũ nằm tại
`tests/fixtures/puzzle_07_unsolvable.json` và `puzzle_08_notunique.json`, dùng
để kiểm tra STUCK (duy nhất nghiệm nhưng không giải tuần tự được) và từ chối
đầu vào nhiều nghiệm; chúng không nằm trong bộ thực nghiệm mặc định.

GUI hiển thị thêm hai case demo trong `data/demo_errors` bên cạnh sáu puzzle:
`demo_error_01_multiple_solutions` có nhiều nghiệm;
`demo_error_02_false_clue` có clue trái với đáp án lưu trong file.
Chọn từng case rồi bấm **Mở puzzle** để xem thông báo từ chối; ván đang chơi
vẫn được giữ nguyên. Hai case này không thuộc bộ thực nghiệm mặc định.

Chạy riêng bộ failure gồm bốn puzzle trên:

```bash
python -m src.verification.experiments tests/fixtures/puzzle_07_unsolvable.json tests/fixtures/puzzle_08_notunique.json data/demo_errors/demo_error_01_multiple_solutions.json data/demo_errors/demo_error_02_false_clue.json --repeats 1 --timeout 60 --output experiments/failure
```

Mỗi lần chạy tạo một thư mục con `run-*` trong đường dẫn `--output` và in
đường dẫn thực tế. Thư mục đó chứa:

- `results.csv`: metrics và outcome cho từng puzzle/cấu hình/lần lặp.
- `summary.json`: số outcome, tổng SAT calls/counters và median thời gian giải của các case SOLVED.
- `manifest.json`: danh sách input, SHA-256, môi trường, cấu hình và định nghĩa metrics.
- `traces/*.json`: chi tiết từng case; trace chỉ chứa dữ liệu công khai.

Biến/clause là **cực đại trên các public KB**, bao gồm KB cuối. SAT calls và
counters tính **Agent + verifier**, không gồm kiểm định offline. `runtime_ms`
là thời gian tổng gồm khởi tạo process, validation và giải; `solve_runtime_ms`
chỉ đo `Controller.run()`. `validation_ms` đo nạp/kiểm định trong worker.
TIMEOUT giữ snapshot gần nhất, không tính truy vấn SAT đang bị ngắt.
`reveal_waves` đếm wave hoàn tất; `deduction_steps` đếm verdict đã chấp nhận,
không tính các thẻ lật sẵn. File tổng hợp vẫn liệt kê mọi outcome, kể cả khi
thống kê median riêng các lần SOLVED.

`baseline` tắt model shortcut ở cả Agent lẫn verifier; `shortcut` dùng model
của KB để bỏ truy vấn giả thiết đã biết SAT. Hai cấu hình dùng cùng DPLL và
encoder, cùng bộ puzzle được kiểm tra hash trước mỗi lần chạy.

Kết quả bộ chính thức hiện tại (`experiments/latest`, lặp 3 lần): **72/72 SOLVED**.
Mỗi cấu hình có 18 case. Tổng SAT calls của baseline/step, baseline/wave,
shortcut/step, shortcut/wave lần lượt là **2526, 2199, 1665, 1401**.
Đây là kết quả của sáu puzzle được chọn; không suy rộng thời gian chạy sang
mọi puzzle cùng kích thước.

## Nhóm
| TV | Module chính |
|----|--------------|
| TV1 | Encoder, KB builder, Game Engine |
| TV2 | Extensions, Loader, Validator, bộ puzzle |
| TV3 | DPLL, GUI |
| TV4 | Logic Agent, Controller |
| TV5 | Semantic evaluator, experiments, integration QA |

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

Sau khi kiểm tra GUI, chạy toàn bộ 8 puzzle bằng cùng bốn cấu hình
(`baseline`/`shortcut` × `step`/`wave`), mỗi cấu hình lặp 3 lần:

```powershell
.\.venv\Scripts\python.exe -m src.verification.experiments --repeats 3 --timeout 30 --output experiments/latest
```

Có thể truyền danh sách file JSON ngay sau tên module để chọn bộ puzzle khác.
Mỗi case chạy trong process riêng; CSV được cập nhật sau từng case và giữ cả
`STUCK`, `INVALID` (không duy nhất nghiệm), `ERROR`, `INCONSISTENT`, `TIMEOUT`.
Puzzle có clue sai với đáp án ẩn bị từ chối ngay khi nạp.

Kết quả:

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

## Nhóm
| TV | Module chính |
|----|--------------|
| TV1 | Encoder, KB builder, Game Engine |
| TV2 | Extensions, Loader, Validator, bộ puzzle |
| TV3 | DPLL, GUI |
| TV4 | Logic Agent, Controller |
| TV5 | Semantic evaluator, experiments, integration QA |

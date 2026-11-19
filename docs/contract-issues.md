# Contract issues (TV4)

Các điểm mơ hồ, mâu thuẫn hoặc lỗi tích hợp phát hiện khi đọc Contract v1.0 và
code các branch hiện có. TV4 **không** tự sửa các phần ngoài phạm vi
(`src/logic/`, `src/sat/`, `src/verification/`, `src/gui/`, `src/game/`);
mục nào cần chủ module sửa thì ghi ở đây để nhóm quyết định.

Mức độ: **Chặn** = làm tích hợp hỏng; **Cần chốt** = nhóm phải thống nhất;
**Ghi nhận** = không gây lỗi, chỉ cần biết.

## Chặn

### 1. Clue FLAVOR làm `validate_clue_truth` crash trên mọi puzzle mẫu
- `validate_clue_truth` (`src/game/validator.py`, TV2) gọi `evaluator.evaluate`
  cho **mọi** clue, kể cả FLAVOR.
- `SemanticEvaluator.evaluate` (`src/verification/semantics.py`, TV5) ném
  `CNFEncodingError` với FLAVOR.
- Đã chạy thử: cả 8 file `data/puzzles/puzzle_0*.json` đều ném
  `CNFEncodingError: FLAVOR is non-logical ...` khi validate.
- Đề xuất: validator bỏ qua clue FLAVOR (hoặc evaluator trả `True`). Chủ module:
  TV2 hoặc TV5.

### 2. Không có API công khai để dựng CNF từ danh sách clue
- `check_uniqueness(full_clues, size)` cần CNF của toàn bộ clue, nhưng
  `CNFEncoder.build_kb` chỉ nhận `PublicState`.
- Dùng `encode_clue` từng clue rồi tự ghép thì phải đọc `encoder.alloc` (thuộc
  tính nội bộ, không có trong contract §10) để lấy `num_aux`.
- Đề xuất: thêm vào `CNFEncoder` một phương thức công khai, ví dụ
  `build_formula(clues: list[Clue]) -> CNFFormula`. Chủ module: TV1 và TV2.

## Cần chốt

### 3. `INCONSISTENT` (outcome) và `InconsistentKBError` (exception)
- Contract §13/§15: KB UNSAT -> `InconsistentKBError`; đồng thời
  `VerdictOutcome.INCONSISTENT` tồn tại. `SATVerdictVerifier.check` (TV1) trả
  `INCONSISTENT`, còn `LogicAgent.classify_all` phải ném exception.
- Đề xuất: Agent luôn ném `InconsistentKBError`. `INCONSISTENT` chỉ là outcome do
  Engine/Verifier trả cho `submit_verdict`. Controller bắt exception và đặt
  trạng thái Auto Solve là INCONSISTENT.

### 4. `Status` thiếu `UNKNOWN` ở contract §9
- §9 định nghĩa `Status` chỉ có CRIMINAL, INNOCENT; nhưng §8, bất biến
  `PublicState` (ô chưa lật có `status=UNKNOWN`) và `classify_all`
  (`dict[str, Status]`) đều cần `UNKNOWN`.
- `src/contracts/enums.py` (TV5) đã có `UNKNOWN`. Đề xuất: giữ `UNKNOWN` và sửa
  văn bản contract §9 cho khớp.
- Hệ quả cần lưu ý: `submit_verdict` phải từ chối `UNKNOWN` (Engine của TV1 đã
  làm: `InvalidActionError`).

### 5. `check_uniqueness` đặt ở Agent hay `PuzzleValidator`
- §12 để trong `LogicAgent`; §19.3 đề nghị chuyển sang `PuzzleValidator` để Agent
  không nhận được toàn bộ clue.
- `validate_puzzle` (TV2) hiện gọi `agent.check_uniqueness`.
- Đề xuất: chốt trước khi tích hợp. Tạm thời TV4 giữ ở `src/agent/uniqueness.py`,
  không gọi từ gameplay.

### 6. Ai ghi `SATQueryTrace`
- Solver chỉ trả `SolverStats` trong `SATResult`; không có lớp nào ghi trace.
- Đề xuất: Agent bọc lời gọi `solver.solve` và ghi
  `SATQueryTrace(assumptions, result, stats)`; solver không biết về trace.

### 7. Engine được gọi submit trên ô đã giải: exception hay outcome
- §13 quy ước ô đã lật -> `InvalidActionError` (khớp `engine.py`), trong khi bất
  biến "rejected verdict không đổi state" gợi ý mọi từ chối đều là outcome.
- Đề xuất: ghi rõ trong contract: `InvalidActionError` cho input sai/ô đã giải,
  outcome cho kết quả logic. Cả hai đều không đổi state.

### 14. Chữ ký `hint` không có danh sách clue
- Contract §12: `hint(state) -> tuple[str, Status] | None`. Nhưng phân công (§5,
  TV4) yêu cầu "hint kèm clue liên quan", và GUI cần highlight các clue đó.
- Tạm thời (không sửa `src/contracts/`): `LogicAgent.hint` giữ đúng chữ ký
  contract, và thêm method riêng
  `hint_with_clues(state) -> tuple[str, Status, list[str]] | None` trả tập
  `clue_id` tối thiểu (greedy deletion theo thứ tự lật, tối thiểu theo bao hàm).
- Đề xuất: đổi `hint` trong contract thành `(cell_id, Status, list[str])`, hoặc
  chính thức thêm `hint_with_clues` vào `LogicAgent` để TV3 (GUI) dùng.

### 15. `classify_all` có trả cả ô đã lật không
- §12 chỉ ghi `classify_all(state) -> dict[str, Status]`, không nói phạm vi.
- Hiện thực: chỉ gồm các ô **chưa lật**, theo thứ tự row-major. Ô đã lật đã có
  status công khai trong `PublicState` nên không cần hỏi lại.
- Đề xuất: ghi rõ điều này vào contract.

### 16. Chưa có kiểu cho kết quả Auto Solve
- §16 liệt kê SOLVED / STUCK / INCONSISTENT / ERROR nhưng `src/contracts/` không
  có enum hay kiểu kết quả tương ứng; GUI (TV3) và experiments (TV5) cần dùng.
- Tạm thời (không sửa `src/contracts/`): định nghĩa `AutoSolveStatus`,
  `AutoSolveResult`, `AutoSolveMetrics` trong `src/controller/controller.py`.
- Đề xuất: chuyển `AutoSolveStatus` vào `src/contracts/enums.py` khi nhóm chốt.

### 17. Định nghĩa metrics cho experiments (TV5)
- §14 yêu cầu ghi rõ đang báo cáo đại lượng nào. `AutoSolveController` tách:
  `metrics.agent` (SAT call suy luận của Agent) và `metrics.verifier` (SAT call
  kiểm chứng bên trong Engine). Không cộng gộp để khỏi trộn định nghĩa.
- `ExperimentResult.sat_calls` cần chọn một: chỉ agent, hay agent + verifier.
  Số `waves` chỉ có nghĩa ở mode "wave"; mode "step" thì waves = steps.
- Verifier nằm ở `src/agent/verifier.py` (`EntailmentVerdictVerifier`), cùng
  interface `check(state, cell_id, verdict)` với `SATVerdictVerifier` của TV1 và
  gắn vào `GameEngine` qua `set_verifier`. Engine không phải sửa.

### 18. Vị trí SAT query trong trace ở mode "wave"
- Mode wave dùng chung một lần phân loại cho cả wave nên không gán được query cho
  từng verdict. Query nằm ở `WaveRecord.queries`; `DeductionStep.queries` của các
  bước trong wave để rỗng. Mode step thì ngược lại. Mỗi query chỉ được ghi một lần.
- Nếu report cần "query chứng minh riêng từng ô" ở mode wave, phải đổi
  `classify_all` để trả query theo từng ô.

## Ghi nhận

### 8. `Clue.params` có giá trị mặc định
`src/contracts/models.py` (TV5) có `params = field(default_factory=dict)`;
contract §9 thì bắt buộc. Không gây lỗi; giữ nguyên.

### 9. `PublicState` frozen nhưng chứa `dict`
`proved_verdicts: dict` khiến `PublicState` không hash được dù là frozen
dataclass. Code hiện tại chỉ so sánh bằng `==`. Đừng dùng `PublicState` làm key
của dict/set; nếu cần cache, dùng khóa riêng (ví dụ tuple các cell đã lật).

### 10. Stub test của TV2 dùng field không có trong `PublicState`
`AgentStub`/`EngineStub` trong `tests/test_loader_validator.py` dùng
`state.revealed_cells`, không tồn tại trong `PublicState` thật. Agent thật chỉ
dựa vào các field ở contract §9. Nên đổi stub khi ghép với Agent thật.

### 11. Thứ tự clause trong `build_kb`
`build_kb` sắp clue theo `clue_id` (chuỗi), không theo row-major. Không ảnh
hưởng đúng/sai và vẫn deterministic; chỉ ảnh hưởng thống kê solver. Fake trong
`tests/fakes/` dùng cùng thứ tự để thay thế trực tiếp.

### 12. Phân công và đường dẫn
- Contract §5 giao Game Engine cho TV1, §13 ghi tiêu đề "TV4 và TV5". Đã thống
  nhất: `src/game/` là code của TV1, TV4 chỉ đọc.
- Thư mục controller là `src/controller/` (không phải `src/app/`).

### 13. `BruteForceSolver` trùng lặp
`tests/test_game_engine.py` (TV1) có một `BruteForceSolver` riêng. Bản trong
`tests/fakes/` thêm giới hạn 25 biến, kiểm tra literal, đếm số lần gọi và
`enumerate_models`. Có thể gộp về một bản sau.

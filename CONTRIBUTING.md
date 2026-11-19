# Quy tắc đặt tên

## Tên branch

Dạng: `<loai>/<mo-ta>`

- `<loai>`: loại công việc (bảng dưới)
- `<mo-ta>`: viết thường, không dấu, các từ nối bằng `-`

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| `feat/` | Thêm chức năng, phương pháp, biến thể mới | `feat/richardson-lucy` |
| `fix/` | Sửa lỗi | `fix/tach-hai-dong-bien-so` |
| `exp/` | Viết hoặc sửa script thí nghiệm E1–E4 | `exp/e3-ablation` |
| `data/` | Thêm dữ liệu, sửa metadata, script xử lý dữ liệu | `data/buoi-chup-2` |
| `docs/` | Tài liệu, dự đoán, báo cáo, slide | `docs/du-doan-diem-gay` |
| `refactor/` | Sắp xếp lại code, không đổi kết quả | `refactor/tach-common` |
| `chore/` | Việc lặt vặt: cài đặt, config, gitignore | `chore/cap-nhat-requirements` |

## Thông điệp commit

Dạng: `<loai>(<pham-vi>): <mo-ta>`

- `<loai>`: giống bảng loại ở trên (không có dấu `/`)
- `<pham-vi>`: phần bị thay đổi, có thể bỏ qua. Ví dụ: `method`, `baseline`, `common`, `metrics`, `e1`…`e4`, `config`, `report`
- `<mo-ta>`: tiếng Việt, ngắn gọn, **động từ đứng đầu**, không chấm cuối câu

| Ví dụ commit |
|---|
| `feat(method): thêm ước lượng L bằng cepstrum` |
| `feat(method): thêm biến thể Richardson–Lucy` |
| `fix(common): sửa lỗi tách hai dòng biển số` |
| `exp(e1): thêm bảng kết quả theo tầng` |
| `exp(e4): vẽ đường điểm gãy dự đoán` |
| `data: thêm 40 ảnh màn trập 1/125` |
| `data(tools): chia dev/eval theo xe` |
| `chore(config): chốt K = 0.01 sau E2` |
| `docs: viết dự đoán điểm gãy` |
| `docs(report): viết mục Phân tích thách thức` |
| `refactor(common): tách hàm nhận dạng ký tự` |

## Quy tắc chung

- Mỗi commit **một ý**. Làm hai việc thì tách hai commit.
- Không viết commit vô nghĩa như `update`, `sua`, `abc`, `final`.
- Tên branch nên cùng loại với các commit bên trong nó (branch `feat/...` chủ yếu chứa commit `feat`).
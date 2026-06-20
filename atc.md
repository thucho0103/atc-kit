Bạn là một chuyên gia lập trình Python cao cấp và kiến trúc sư hệ thống AI Agent. Hãy giúp tôi xây dựng một bộ công cụ CLI toàn diện bằng Python có tên là `atc` (agent-tool-cli). 

Mục tiêu của bộ CLI này là làm "cánh tay nối dài" cho một AI Agent để tương tác với GitHub, GitLab và Jira (API v2). Vì đối tượng sử dụng là Agent, mã nguồn cần được tối ưu để trả về kết quả cực kỳ tinh gọn (tiết kiệm token) và xử lý lỗi chặt chẽ (tuyệt đối không quăng traceback hệ thống dài dòng).

### 1. Yêu cầu Công nghệ & Xác thực:
- Ngôn ngữ: Python 3.10+
- Thư viện CLI: Dùng `typer` (để code sạch và tự động sinh --help rõ ràng).
- Thư viện API: Dùng `PyGithub` (GitHub), `python-gitlab` (GitLab), và `jira` (Jira Cloud API v2).
- Xác thực (Auth): Đọc thông tin cấu hình từ biến môi trường (Environment Variables):
  - GITHUB_TOKEN
  - GITLAB_TOKEN, GITLAB_URL (mặc định là https://gitlab.com)
  - JIRA_SERVER_URL, JIRA_USER_EMAIL, JIRA_API_TOKEN (Atlassian API token — Basic Auth)
  - JIRA_PERSONAL_ACCESS_TOKEN (tuỳ chọn: PAT mới, lấn át email + API token nếu được set)
  - JIRA_API_VERSION (tuỳ chọn: `2` mặc định — Cloud canonical — | `3` | `latest` cho DC)

### 2. Cấu trúc câu lệnh CLI mong muốn:

Cú pháp tổng quát: `devops-tools [platform/service] [action] [options]`

#### Nhóm lệnh 1: Git Nền tảng (Platform: `github` hoặc `gitlab`)
Hỗ trợ các lệnh sau cho cả hai nền tảng:
- `create-pr` / `create-mr`: Nhận vào `--repo` (hoặc project ID), `--title`, `--source`, `--target`, `--body`.
- `get-pr` / `get-mr`: Nhận vào `--repo` và `--id`.
- `list-prs` / `list-mrs`: Nhận vào `--repo` và `--status` (open, closed, merged).

#### Nhóm lệnh 2: Quản lý Jira (Platform: `jira`)
- `get-issue`: Nhận vào `--ticket-id` (Ví dụ: PROJ-123).
- `update-status`: Nhận vào `--ticket-id` và `--status` (Ví dụ: "In Progress", "Done"). Tự động chuyển đổi tên Status dạng chữ sang Transition ID tương ứng trong Jira. Nếu sai status, trả về danh sách status hợp lệ của ticket đó.
- `add-comment`: Nhận vào `--ticket-id` và `--body`.
- `create-issue`: Nhận vào `--project`, `--summary`, `--description`, `--type` (Task, Bug, Story) và tùy chọn `--mapping-file` (đường dẫn tới file JSON chứa giá trị của các custom fields).
- `scan-fields` (Lệnh trợ giúp cấu hình): Nhận vào `--url-or-key` (Có thể là URL của issue như `https://domain.atlassian.net/browse/PROJ-123` hoặc chỉ cần Project Key `PROJ`). Code sẽ dùng Regex tách lấy Project Key, gọi API (`createmeta` hoặc parse issue mẫu) để quét và trả về danh sách các Custom Fields (Tên hiển thị và Field ID hệ thống) dưới dạng JSON để phục vụ việc làm file mapping sau này.

### 3. Nguyên tắc tối ưu cho AI Agent (QUAN TRỌNG):
- Đầu ra (Output): Mặc định trả về JSON siêu tinh gọn hoặc chuỗi văn bản thuần túy. Lọc bỏ 90-95% metadata thừa (như avatar_url, các object lồng nhau phức tạp, các trường trống). Chỉ trả về các trường thông tin cốt lõi nhất.
- Riêng phần Jira Description (đang ở dạng cấu trúc ADF JSON phức tạp), hãy viết hàm convert nó về dạng văn bản thuần (Plain Text) hoặc Markdown trước khi trả về để Agent dễ đọc hiểu và tiết kiệm token.
- Xử lý lỗi (Error Handling): Bọc toàn bộ các hàm trong khối try-catch. Khi có lỗi (sai token, sai tên nhánh, sai định dạng field), chỉ trả về một chuỗi thông báo ngắn gọn: "Error: [Lý do lỗi]" và kết thúc bằng `exit(1)`.

Hãy cung cấp cho tôi:
1. File `requirements.txt` đầy đủ.
2. Cấu trúc thư mục dự án tường minh, tách biệt mã nguồn xử lý logic của từng nền tảng (github, gitlab, jira) và file chạy CLI chính.
3. Mã nguồn chi tiết cho các file.
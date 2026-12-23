# -*- coding: utf-8 -*-
"""Gửi thử một câu "xin chào" tới API AI để kiểm tra cấu hình (G0.06–G0.08).

Mục đích:
- Đọc API_KEY, MODEL_NAME và các tùy chọn AI từ file .env bằng python-dotenv
  (thông qua doc_cau_hinh_ai của core/ai_client.py).
- Gửi đúng một tin nhắn "xin chào" tới cổng chat completions tương thích OpenAI
  và in phản hồi của AI để xác nhận key/model/cổng hoạt động.
- Xử lý lỗi dễ hiểu: thiếu cấu hình, mất mạng, timeout, key sai, hết hạn mức
  hoặc giới hạn tần suất gọi (HTTP 429), lỗi máy chủ 5xx.
- Không in/ghi API_KEY ra màn hình hay log; không đưa key vào thông báo lỗi.

CẢNH BÁO DỮ LIỆU: Script chỉ gửi câu cố định "xin chào", không gửi ảnh hay dữ
liệu CCCD. Không dùng ảnh/nội dung CCCD thật với gói API miễn phí.

Cách chạy thử (sau khi đã điền API_KEY và MODEL_NAME trong .env):
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_api_xin_chao.py

Kết quả mong đợi:
- Thành công: in dòng "Gọi API thành công. Phản hồi:" kèm câu trả lời của AI,
  mã thoát 0.
- Thất bại: in "LỖI cấu hình AI: ..." hoặc "LỖI gọi API: ..." bằng tiếng Việt
  dễ hiểu, không lộ API_KEY, mã thoát 1.
"""

# Thư viện chuẩn: xử lý JSON khi gửi/nhận dữ liệu
import json
# Thư viện chuẩn: nhận biết lỗi timeout socket
import socket
# Thư viện chuẩn: thêm thư mục gốc vào sys.path khi chạy trực tiếp
import sys
# Thư viện chuẩn: làm việc với đường dẫn
from pathlib import Path
# Thư viện chuẩn: nhận biết kết nối bị ngắt giữa chừng
from http.client import HTTPException
# Thư viện chuẩn: xử lý lỗi HTTP và lỗi kết nối mạng
from urllib.error import HTTPError, URLError
# Thư viện chuẩn: tạo yêu cầu POST và mở kết nối HTTP
from urllib.request import Request, urlopen

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thêm thư mục gốc dự án vào sys.path để import được core.ai_client
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào đầu danh sách đường dẫn tìm module
    sys.path.insert(0, str(GOC_DU_AN))

# Đọc cấu hình AI từ .env và đặt lại bộ đếm gọi AI dùng chung
from core.ai_client import dat_lai_bo_dem_ai, doc_cau_hinh_ai

# Câu thử cố định, không chứa dữ liệu CCCD thật
CAU_HOI = "xin chào"


# Gửi câu "xin chào" tới AI, trả (noi_dung_tra_loi, ly_do_loi)
def gui_xin_chao(cau_hinh, ham_urlopen=None):
    """Gửi đúng một yêu cầu chat completions; lỗi trả (None, lý do tiếng Việt)."""
    # Hàm mở kết nối mặc định là urlopen của thư viện chuẩn
    if ham_urlopen is None:
        # Dùng urlopen hiện hành của module (có thể bị thay khi kiểm thử)
        ham_urlopen = urlopen
    # Body tối giản: tên model và một tin nhắn của người dùng
    than_yeu_cau = {
        # Tên model đọc từ MODEL_NAME trong .env
        "model": cau_hinh["model"],
        # Chỉ gồm đúng câu "xin chào"
        "messages": [{"role": "user", "content": CAU_HOI}],
    }
    # Header chung cho phản hồi JSON
    cac_header = {"Content-Type": "application/json", "Accept": "application/json"}
    # Chỉ gửi Authorization khi có API_KEY (không in key ra đâu cả)
    if cau_hinh["api_key"]:
        # Gắn key vào header Bearer, chỉ tồn tại trong bộ nhớ
        cac_header["Authorization"] = "Bearer " + cau_hinh["api_key"]
    # Chuẩn bị yêu cầu POST; lỗi tạo yêu cầu được báo gọn, không lộ key
    try:
        # Chuyển body sang JSON UTF-8
        du_lieu_gui = json.dumps(than_yeu_cau, ensure_ascii=False).encode("utf-8")
        # Tạo đối tượng yêu cầu HTTP tới địa chỉ /chat/completions đã chuẩn hóa
        yeu_cau = Request(cau_hinh["url"], data=du_lieu_gui, headers=cac_header, method="POST")
    except (TypeError, ValueError):
        # Không dựng được yêu cầu thì dừng, không gửi mạng
        return None, "Không tạo được yêu cầu gửi AI."
    # Gửi HTTP và đọc phản hồi; phân loại lỗi để báo dễ hiểu
    try:
        # Mở kết nối với timeout đã cấu hình và tự đóng sau khi đọc
        with ham_urlopen(yeu_cau, timeout=cau_hinh["timeout_giay"]) as phan_hoi:
            # Đọc toàn bộ nội dung trả về dạng byte
            than_phan_hoi = phan_hoi.read()
    # Lỗi có mã HTTP (4xx/5xx)
    except HTTPError as loi:
        # Lấy mã lỗi, không đọc body để tránh lộ dữ liệu
        ma_http = loi.code
        # Đóng đối tượng lỗi để giải phóng kết nối
        try:
            # Bỏ qua lỗi khi đóng
            loi.close()
        except Exception:
            # Không để lỗi đóng che lỗi chính
            pass
        # 429: hết hạn mức hoặc bị giới hạn tần suất
        if ma_http == 429:
            # Báo đúng bản chất lỗi, không thử lại trong bài thử đơn giản này
            return (
                None,
                "AI báo hết hạn mức hoặc giới hạn tần suất gọi (HTTP 429); "
                "hãy chờ vài phút hoặc kiểm tra hạn mức tài khoản rồi thử lại.",
            )
        # 402: tài khoản hết số dư/gói
        if ma_http == 402:
            # Báo hết số dư
            return None, "Tài khoản AI không đủ số dư hoặc đã hết hạn mức (HTTP 402)."
        # 401/403: key sai hoặc không đủ quyền
        if ma_http in (401, 403):
            # Báo key không hợp lệ, không lặp lại giá trị key
            return None, f"API_KEY không hợp lệ hoặc không đủ quyền gọi AI (HTTP {ma_http})."
        # 404: sai địa chỉ hoặc tên model
        if ma_http == 404:
            # Gợi ý kiểm tra lại cấu hình
            return (
                None,
                "Không tìm thấy địa chỉ AI hoặc tên model không đúng (HTTP 404); "
                "hãy kiểm tra AI_BASE_URL và MODEL_NAME.",
            )
        # 400/422: yêu cầu sai định dạng
        if ma_http in (400, 422):
            # Gợi ý kiểm tra model/cấu hình
            return None, f"Yêu cầu gửi AI không hợp lệ (HTTP {ma_http}); hãy kiểm tra MODEL_NAME."
        # 5xx: máy chủ AI đang lỗi tạm thời
        if 500 <= ma_http <= 599:
            # Báo lỗi máy chủ để thử lại sau
            return None, f"Máy chủ AI đang lỗi (HTTP {ma_http}); hãy thử lại sau."
        # Các mã khác vẫn nêu mã để dễ tra cứu
        return None, f"AI trả về lỗi HTTP {ma_http}."
    # Lỗi kết nối mạng/URL (có thể bọc timeout bên trong)
    except URLError as loi:
        # Phân biệt timeout với mất mạng chung
        if isinstance(loi.reason, (TimeoutError, socket.timeout)):
            # Báo quá thời gian chờ
            return None, f"Quá thời gian chờ phản hồi AI ({cau_hinh['timeout_giay']:g} giây)."
        # Còn lại coi là mất mạng/không kết nối được
        return None, "Mất mạng hoặc không kết nối được tới máy chủ AI."
    # Timeout xảy ra trực tiếp
    except (TimeoutError, socket.timeout):
        # Báo quá thời gian chờ kèm số giây đã cấu hình
        return None, f"Quá thời gian chờ phản hồi AI ({cau_hinh['timeout_giay']:g} giây)."
    # Kết nối bị ngắt giữa chừng
    except HTTPException:
        # Báo kết nối bị ngắt
        return None, "Kết nối tới máy chủ AI bị ngắt giữa chừng."
    # Lỗi hệ thống mạng khác
    except OSError:
        # Báo mất mạng
        return None, "Mất mạng hoặc không kết nối được tới máy chủ AI."
    # Mọi lỗi bất ngờ khác: không làm sập, không lộ chi tiết
    except Exception:
        # Báo lỗi chung
        return None, "Lỗi không xác định khi gửi yêu cầu tới AI."
    # Đọc phản hồi theo định dạng chat completions
    try:
        # Giải mã UTF-8 và phân tích JSON
        goi_json = json.loads(than_phan_hoi.decode("utf-8"))
        # Lấy nội dung câu trả lời của lựa chọn đầu tiên
        noi_dung = goi_json["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError):
        # Báo phản hồi không đúng định dạng
        return None, "Không đọc được phản hồi của AI (không đúng định dạng chat completions)."
    # Nội dung phải là chuỗi và không rỗng
    if not isinstance(noi_dung, str) or not noi_dung.strip():
        # Báo phản hồi rỗng/sai kiểu
        return None, "AI trả về nội dung rỗng hoặc không phải chuỗi."
    # Thành công: trả nội dung câu trả lời
    return noi_dung, None


# Chạy chương trình khi gọi file trực tiếp bằng dòng lệnh
def main():
    """Đọc .env, gọi thử AI bằng câu 'xin chào' và in kết quả."""
    # Đặt lại bộ đếm dùng chung trước khi gọi
    dat_lai_bo_dem_ai()
    # Đọc cấu hình từ .env; G0.07 yêu cầu báo lỗi rõ nếu thiếu API_KEY với dịch vụ cloud
    cau_hinh, ly_do = doc_cau_hinh_ai(bat_buoc_api_key=True)
    # Thiếu/sai cấu hình thì in lý do dễ hiểu và thoát mã 1
    if cau_hinh is None:
        # In lỗi cấu hình (không có key trong thông báo)
        print(f"LỖI cấu hình AI: {ly_do}")
        # Trả mã lỗi cho hệ điều hành
        return 1
    # Nhắc an toàn ngắn trước khi gọi mạng thật
    print('LƯU Ý: chỉ gửi câu "xin chào", không gửi ảnh hay dữ liệu CCCD thật.')
    # In model và địa chỉ cổng (không in key)
    print(f"Model: {cau_hinh['model']} | Cổng: {cau_hinh['url']}")
    # Gọi AI với câu thử cố định
    noi_dung, ly_do = gui_xin_chao(cau_hinh)
    # Có lỗi thì in lý do tiếng Việt và trả mã 1
    if noi_dung is None:
        # In lỗi gọi API, không chứa key
        print(f"LỖI gọi API: {ly_do}")
        # Trả mã lỗi
        return 1
    # Thành công: in phản hồi AI nhận được
    print("Gọi API thành công. Phản hồi:")
    # In nguyên văn câu trả lời
    print(noi_dung)
    # Trả mã 0
    return 0


# Chỉ chạy main() khi file được gọi trực tiếp
if __name__ == "__main__":
    # Thoát với mã trả về của main()
    raise SystemExit(main())

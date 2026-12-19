# Hệ Thống Tự Động Định Giá BĐS Thuê Trọ Sinh Viên TP.HCM (AVM)

> **Môn học**: Lập trình Phân tích Dữ liệu (DAP / 2101681) — Final Project  
> **Phạm vi**: Toàn TP.HCM | **Biến mục tiêu ($y$)**: `gia_thue_trieu_thang` (Triệu VNĐ/tháng)  
> **3 phân khúc mục tiêu**: `phong_tro_ktx` (phòng trọ/KTX/sleepbox), `can_ho` (căn hộ/CCMN/CHDV/studio), `nha_nguyen_can` (nhà nguyên căn)

---

## 1. Cấu Trúc Thư Mục Dự Án

```text
DAP26-main/
├── README.md                                           # Hướng dẫn tổng quan & tái lập dự án
├── HANDOFF.md                                          # Tài liệu kiến trúc & lịch sử xử lý dữ liệu
├── DAP26_BT3_Dataset_Cleaned.csv                       # Tập dữ liệu sạch chính (16.338 dòng, 18 cột)
├── DAP26_BT3_Notebook_PhanTich_EDA.ipynb               # Notebook EDA & kiểm chứng tái lập (17 ô code)
├── DAP26_BT3_BaoCao_EDA_Va_XuLyDuLieu.md               # Báo cáo phân tích & xử lý dữ liệu thiếu/ngoại lai
├── .streamlit/
│   └── config.toml                                     # Cấu hình giao diện sáng/tối cho Streamlit
├── data/
│   ├── 01_raw/                                         # Tầng 1: Dữ liệu cào thô từ CafeLand
│   │   └── raw_cafeland_thue_detailed_20000.csv
│   ├── 02_intermediate/                                # Tầng 2: Dữ liệu đã làm giàu (Regex + Gemini LLM)
│   │   └── raw_cafeland_thue_summary_20000_enriched.csv  # 20.000 tin đã trích xuất tiện ích
│   └── 03_processed/                                   # Tầng 3: Tập dữ liệu chuẩn hóa sẵn sàng cho ML
│       ├── gold_student_rental_train_from_20000.csv    # Tập vàng chính (16.338 dòng)
│       ├── gold_student_rental_train_from_20000.json   # Metadata & đặc tả dữ liệu JSON
│       ├── gold_student_rental_train.csv               # Bản mẫu nhỏ (37 dòng)
│       └── gold_student_rental_train.json
├── src/
│   ├── requirements.txt                                # Thư viện cho pipeline thu thập & làm giàu
│   ├── config.example.json                             # Mẫu cấu hình JSON (không chứa API key)
│   ├── architecture_student_rental_src.md              # Tài liệu kiến trúc mã nguồn src/
│   ├── crawler_rental.py                               # Bộ cào dữ liệu thuê trọ TP.HCM (Summary & Detail)
│   ├── llm_extractor.py                                # Trích xuất tiện ích 2 giai đoạn (Regex + Mega-Batch LLM)
│   ├── standardize_data.py                             # Chuẩn hóa giá, diện tích, quận/huyện & nội suy
│   └── main.py                                         # Điều phối toàn bộ pipeline (Menu CLI & tham số)
├── model_gia_thue/
│   ├── HUONG_DAN.txt                                   # Hướng dẫn chi tiết sử dụng 2 model dự đoán
│   ├── requirements.txt                                # Thư viện cho mô hình học máy
│   ├── predict.py                                      # CLI dự đoán & so sánh giá rao vs. dự báo (+ biểu đồ)
│   ├── rental_models.py                                # Bộ kiểm tra đầu vào & hàm dự đoán dùng chung
│   ├── train_avm.py                                    # Tiền xử lý & định nghĩa mô hình tương thích LightGBM
│   ├── train_new.py                                    # Script huấn luyện đối chiếu ExtraTrees
│   ├── example.json                                    # Tin mẫu dự đoán
│   ├── example_compare.json                            # Tin mẫu so sánh giá rao vs. dự báo
│   ├── data/
│   │   └── split_membership.csv                        # Bảng phân hoạch cố định fit/calibration/test (14.185 tin)
│   ├── models/
│   │   ├── lightgbm_existing.joblib                    # Model chính: LightGBM (thuộc tính + TF-IDF tiêu đề)
│   │   └── extratrees_new.joblib                       # Model đối chiếu: ExtraTrees (chỉ thuộc tính cấu trúc)
│   └── evaluation/
│       ├── comparison.csv                              # Bảng so sánh MAE, RMSE, R², MAPE, độ phủ 90%
│       ├── report.json                                 # Báo cáo đánh giá & giới hạn mô hình
│       ├── segments.csv                                # Đánh giá chi tiết theo 3 phân khúc
│       ├── new_cv.csv                                  # Kết quả 5-fold GroupKFold cho ExtraTrees
│       └── existing_metrics.json                       # Chỉ số & SHA256 nguồn của LightGBM
└── app/
    ├── requirements.txt                                # Thư viện cho Web Dashboard (bao gồm model_gia_thue)
    ├── dashboard.py                                    # Ứng dụng Streamlit offline-first (3 góc nhìn)
    ├── url_valuator.py                                 # Bộ đọc & định giá trực tiếp từ link CafeLand
    ├── assets/
    │   ├── hcmc_districts.geojson                      # Bản đồ ranh giới 22 quận/huyện/TP. Thủ Đức
    │   └── SOURCES.md                                  # Nguồn & giấy phép dữ liệu bản đồ GeoJSON
    └── tests/
        ├── test_dashboard_map.py                       # Kiểm thử chuẩn hóa đa giác bản đồ Plotly
        └── test_url_valuator.py                        # Kiểm thử lọc URL, ẩn thông tin liên hệ & dự đoán
```

---

## 2. Cài Đặt Môi Trường

Môi trường đã kiểm thử: **Windows, Python 3.13** (hỗ trợ Python 3.11+). Mở PowerShell tại thư mục gốc `DAP26-main`:

```powershell
# Kích hoạt môi trường ảo có sẵn (hoặc tạo mới: python -m venv .venv)
.\.venv\Scripts\Activate.ps1

# Cài đặt đầy đủ thư viện cho pipeline, EDA notebook, ML và Web Dashboard
python -m pip install -r src\requirements.txt
python -m pip install -r app\requirements.txt
python -m pip install nbformat ipykernel seaborn jinja2
```

---

## 3. Hướng Dẫn Chạy Tái Lập Tuần Tự

### Bước 1: Pipeline thu thập, làm giàu & chuẩn hóa dữ liệu (`src/`)

> Để chạy bước `enrich` (gọi Gemini API), tạo file `src\.env` (không commit lên Git) chứa:
> ```env
> GEMINI_API_KEY=your_api_key_here
> GEMINI_MODEL=Gemini 3.1 Flash Lite
> ```

Mở terminal tại thư mục `src/`:

```powershell
cd src

# Kiểm tra hiện trạng kho dữ liệu (01_raw -> 02_intermediate -> 03_processed)
python main.py --step status

# Cào nhanh dữ liệu tóm tắt từ CafeLand (3 danh mục chuẩn TP.HCM)
python main.py --step crawl_summary --count 50 --category all
# Hoặc cào sâu 20 trường chi tiết:
# python main.py --step crawl_detail --count 50 --category all

# Làm giàu tiện ích sinh viên (Pass 1 Regex + Pass 2 Mega-Batch Gemini LLM)
python main.py --step enrich --batch_size 100

# Làm sạch, lọc 3 lớp, nội suy & xuất tập dữ liệu vàng vào data/03_processed/
python main.py --step standardize

# Hoặc mở menu tương tác (chọn 1-6):
python main.py
```

---

### Bước 2: Phân tích khám phá dữ liệu (EDA) & Kiểm chứng làm sạch

1. Mở thư mục gốc `DAP26-main` trong VS Code (hoặc chạy `jupyter notebook`).
2. Mở file `DAP26_BT3_Notebook_PhanTich_EDA.ipynb` và chọn kernel là `.venv` của dự án.
3. Chạy **Kernel → Restart & Run All**.
   - Notebook sử dụng **đường dẫn tương đối** đọc `data/02_intermediate/raw_cafeland_thue_summary_20000_enriched.csv` và `data/03_processed/gold_student_rental_train_from_20000.csv/.json`.
   - Tự động đối chiếu khớp **16.338 / 16.338** bản ghi theo ID/URL, sinh đầy đủ các bảng kiểm định, 11 biểu đồ phân tích (bao gồm treemap Plotly tương tác) và xuất file `gold_student_rental_cleaned_eda.csv`.
   - Xem thêm báo cáo tổng hợp phương pháp xử lý thiếu & ngoại lai tại `DAP26_BT3_BaoCao_EDA_Va_XuLyDuLieu.md`.

---

### Bước 3: Dự đoán & So sánh giá thuê bằng mô hình ML (`model_gia_thue/`)

Mở terminal tại thư mục `model_gia_thue/` (xem chi tiết tại `model_gia_thue/HUONG_DAN.txt`):

```powershell
cd model_gia_thue

# Dự đoán giá thuê (triệu VNĐ/tháng) + khoảng dự đoán 90% bằng cả 2 model
python predict.py --model both --input example.json

# So sánh giá rao với giá dự đoán, xuất bảng CSV và biểu đồ scatter PNG
python predict.py --model both --input example_compare.json --compare --output bang_so_sanh.csv --plot bieu_do_so_sanh.png
```

#### Kết quả đánh giá thực đo trên tập kiểm tra (2.615 tin holdout / 14.185 tin sau khử trùng lặp)

| Chỉ số | LightGBM (`lightgbm_existing.joblib`) | ExtraTrees (`extratrees_new.joblib`) |
| :--- | :---: | :---: |
| **Test MAE** (triệu VNĐ/tháng) | **2,83** | 3,51 |
| **Test RMSE** (triệu VNĐ/tháng) | **4,50** | 5,40 |
| **Test $R^2$** | **0,752** | 0,644 |
| **Test MAPE** | **23,23%** | 29,57% |
| **Tỷ lệ sai số $\le 20\%$** | **59,46%** | 51,13% |
| **Độ phủ khoảng 90% (theo tin)** | **89,79%** | 89,02% |

> **Tái huấn luyện**: 2 file mô hình đã được đóng gói sẵn trong `model_gia_thue/models/` kèm toàn bộ bảng đánh giá tại `model_gia_thue/evaluation/`. Nếu cần tái huấn luyện và đánh giá lại `extratrees_new` trên đúng phân hoạch cố định (`model_gia_thue/data/split_membership.csv`), chạy `python -u train_new.py` từ thư mục `model_gia_thue/` (không ghi đè model LightGBM cũ).

---

### Bước 4: Kiểm thử tự động & Chạy Web Dashboard (`app/`)

Từ thư mục gốc `DAP26-main`:

```powershell
# 1. Chạy bộ kiểm thử đơn vị (7 unit tests cho bản đồ GeoJSON & bộ đọc URL CafeLand)
python -m unittest discover -s app\tests -v

# 2. Khởi chạy Web Dashboard Streamlit (mở tại http://localhost:8501)
python -m streamlit run app\dashboard.py
```

Web Dashboard gồm 3 màn hình chính:
1. **Market Map**: Bản đồ nhiệt giá thuê theo 22 quận/huyện/TP. Thủ Đức (chạy offline với `hcmc_districts.geojson`) và bộ lọc phân khúc.
2. **Valuation & URL**: Định giá bằng form nhập thông số hoặc dán trực tiếp URL tin đăng CafeLand (`url_valuator.py` tự bóc tách đặc trưng, ẩn thông tin liên hệ cá nhân và đối chiếu với khoảng dự đoán 90%).
3. **Evaluation**: Trình bày bảng so sánh hiệu năng, phân tích theo phân khúc và giới hạn mô hình.

---

## 4. Đặc Tả Các Biến Dữ Liệu Huấn Luyện (Gold Features)

| Tên biến | Kiểu | Ý nghĩa định giá |
| :--- | :--- | :--- |
| `gia_thue_trieu_thang` | `Float` | **Biến mục tiêu ($y$)**: Giá thuê hàng tháng (Triệu VNĐ/tháng, phạm vi $0{,}5\text{–}40{,}0$) |
| `dien_tich_m2` | `Float` | Diện tích mặt sàn sử dụng ($m^2$, phạm vi $5{,}0\text{–}350{,}0$) |
| `don_gia_nghin_m2` | `Float` | Đơn giá thuê ($1.000$ VNĐ / $m^2$ / tháng) — chỉ dùng cho EDA, **loại khỏi đặc trưng ML để tránh rò rỉ mục tiêu** |
| `quan_huyen` | `Category` | 22 Quận/Huyện/TP. Thủ Đức thuộc TP.HCM và nhóm `"Khác"` |
| `property_type` | `Category` | 1 trong 3 loại: `phong_tro_ktx`, `can_ho`, `nha_nguyen_can` |
| `so_phong_ngu` | `Integer` | Số phòng ngủ (Phòng trọ / Studio mặc định = 1, Nhà nguyên căn mặc định = 2) |
| `so_toilet` | `Integer` | Số nhà vệ sinh / WC |
| `has_wc_rieng` | `Binary (0/1)` | 1: WC riêng/khép kín; 0: WC chung |
| `has_gac_lung` | `Binary (0/1)` | 1: Có gác lửng/gác xép; 0: Không |
| `has_may_lanh` | `Binary (0/1)` | 1: Có máy lạnh; 0: Không |
| `gio_tu_do` | `Binary (0/1)` | 1: Giờ giấc tự do/khóa vân tay; 0: Chung chủ/giới nghiêm |
| `cho_nau_an` | `Binary (0/1)` | 1: Cho phép nấu ăn/có bếp; 0: Không |
| `is_full_furniture` | `Binary (0/1)` | 1: Đầy đủ nội thất; 0: Phòng trống |

---

## 5. Giới Hạn & Lưu Ý Sử Dụng

* Dữ liệu phản ánh **giá rao lịch sử** từ tin đăng CafeLand, không đại diện cho giá giao dịch thực tế hay thẩm định thị trường hiện hành.
* Khoảng **53%** bản ghi có `quan_huyen = "Khác"` do tin gốc thiếu tên quận chuẩn; nhóm này được giữ minh bạch thay vì suy đoán mù quáng và tách khỏi xếp hạng địa bàn.
* Khi giá rao thấp hơn giá dự đoán, chỉ nên xem là tín hiệu gợi ý kiểm tra thêm — cần xác minh trực tiếp tin gốc (giá theo người hay theo phòng, phí điện nước/dịch vụ, tình trạng phòng).

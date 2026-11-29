# Báo cáo tối ưu công suất bằng chuỗi Markov thời gian rời rạc (DTMC)

Mô hình DTMC hữu hạn mô phỏng riêng hàng đợi quầy đăng ký và hàng đợi bác sĩ theo từng chuyên khoa. Kết quả dưới đây dùng các tham số đã hiệu chỉnh từ dữ liệu lịch sử và xét riêng tình huống quá tải, sức chứa phòng chờ hữu hạn.

## 1. Dữ liệu và cấu hình mô hình
- **Số lượt khám trong dữ liệu:** 2,549 lượt tại 8 chuyên khoa, qua 156 ngày hoạt động.
- **Lưu lượng đến giờ cao điểm toàn phòng khám:** 55.72 bệnh nhân/giờ.
- **Sức chứa khu vực đăng ký:** 35 bệnh nhân.
- **Bước thời gian:** 3 giây cho quầy đăng ký; 5 giây cho hàng đợi bác sĩ.
- DTMC có sức chứa hữu hạn, nhờ đó ước lượng được xác suất đầy phòng chờ và bệnh nhân bị từ chối ngay cả khi nhu cầu vượt công suất phục vụ.

## 2. Giai đoạn 1 — Quầy đăng ký
| Phương án | Số quầy | Mức sử dụng mỗi quầy | Xác suất hàng đợi trên 5 người | Số người chờ TB | Thời gian chờ TB (phút) | Tổng thời gian tại quầy (phút) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cơ sở dùng chung | 5 | 90.2% | 39.3% | 5.96 | 6.44 | 11.32 |
| Tối ưu tĩnh dùng chung | **6** | **75.4%** | **7.1%** | **1.22** | **1.31** | **6.18** |
| Bố trí dự phòng linh hoạt | trung bình 5.24 | 90.5% | 11.8% | 1.86 | 2.00 | 6.87 |

## 3. Giai đoạn 2 — Định biên bác sĩ theo chuyên khoa
| Chuyên khoa | Sức chứa phòng chờ | Bác sĩ cơ sở | Bác sĩ tối ưu | Xác suất hàng đợi trên 5 người (cơ sở → tối ưu) | Thời gian chờ bác sĩ (cơ sở → tối ưu, phút) | Tổng chờ nối tiếp tối ưu (phút) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tim mạch | 22 | 2 | **3** | 45.2% → **2.0%** | 58.36 → **5.54** | **11.72** |
| Da liễu | 22 | 2 | **3** | 40.8% → **1.7%** | 52.72 → **5.11** | **11.29** |
| Tai Mũi Họng | 22 | 2 | **3** | 41.4% → **1.7%** | 48.86 → **4.72** | **10.90** |
| Nội tổng quát | 28 | 3 | **4** | 56.8% → **5.9%** | 52.40 → **6.67** | **12.85** |
| Phụ khoa | 22 | 2 | **3** | 43.4% → **1.9%** | 54.32 → **5.20** | **11.38** |
| Thần kinh | 22 | 2 | **3** | 46.9% → **2.1%** | 58.42 → **5.50** | **11.68** |
| Chấn thương chỉnh hình | 22 | 2 | **3** | 43.9% → **1.9%** | 56.17 → **5.36** | **11.54** |
| Nhi khoa | 22 | 2 | **3** | 38.5% → **1.6%** | 51.70 → **5.08** | **11.26** |

- **Tổng số bác sĩ giờ cao điểm:** tăng từ 17 lên 25 (bổ sung 8).

## 4. Độ trễ sau cao điểm và kiểm thử quá tải
- Nội tổng quát với cấu hình cơ sở còn 8.32 bệnh nhân trong hàng đợi khi kết thúc cao điểm; sau 30 phút thấp điểm còn 8.31.
- Với định biên tối ưu, hàng đợi cuối giờ cao điểm là 1.10; sau 30 phút còn 1.08.
- **Kiểm thử nhu cầu tăng 125%:** tại Nội tổng quát, xác suất đầy phòng chờ ở cấu hình cơ sở là 16.64%; khi tăng lên 5 bác sĩ, chỉ số này giảm còn 0.0050%.

Kết quả là ước tính theo giả định DTMC, dung lượng phòng chờ và tham số hiệu chỉnh; cần đối chiếu với kế hoạch vận hành thực tế trước khi áp dụng.

# Báo cáo tối ưu công suất phòng khám giờ cao điểm

Báo cáo này tổng hợp phân tích hàng đợi nối tiếp gồm quầy đăng ký (Giai đoạn 1) và hàng đợi bác sĩ riêng theo chuyên khoa (Giai đoạn 2). Các số liệu thực nghiệm được lấy từ `data.csv`; kết quả mô phỏng và đề xuất nhân sự được trình bày riêng.

## 1. Dữ liệu và điểm nghẽn
- **Phạm vi dữ liệu:** 2,549 lượt khám trong 156 ngày hoạt động, từ 2024-01-01 đến 2024-06-29.
- **Thời gian chờ bác sĩ trung bình:** giờ cao điểm 50.68 phút; giờ thấp điểm 35.32 phút.
- **Tổng thời gian chờ trung bình:** cao điểm 61.01 phút; thấp điểm 45.16 phút.
- **Tỷ lệ hài lòng:** cao điểm 42.4%; thấp điểm 62.2%.
- **Nguồn điểm nghẽn:** chờ bác sĩ 2,500 lượt; đăng ký 49 lượt.
- **Ngưỡng hài lòng thực nghiệm:** tỷ lệ hài lòng là 100.0% khi tổng thời gian chờ không quá 39 phút, và 40.7% khi chờ từ 40 phút.

## 2. Tham số theo chuyên khoa
Lưu lượng đến giờ cao điểm được hiệu chỉnh từ thời gian chờ quan sát và mô hình Kingman G/G/c. Số bác sĩ cơ sở là số bác sĩ riêng biệt có trong dữ liệu.

| Chuyên khoa | Bác sĩ cơ sở | Thời lượng khám TB (phút) | Lưu lượng cao điểm (bệnh nhân/giờ) | Công suất mỗi bác sĩ (bệnh nhân/giờ) | Mức sử dụng cơ sở |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Tim mạch | 2 | 17.30 | 6.41 | 3.47 | 92.4% |
| Da liễu | 2 | 17.08 | 6.38 | 3.51 | 90.8% |
| Tai Mũi Họng | 2 | 15.63 | 6.99 | 3.84 | 91.0% |
| Nội tổng quát | 3 | 17.06 | 10.08 | 3.52 | 95.6% |
| Phụ khoa | 2 | 16.68 | 6.60 | 3.60 | 91.7% |
| Thần kinh | 2 | 16.77 | 6.66 | 3.58 | 93.0% |
| Chấn thương chỉnh hình | 2 | 17.07 | 6.46 | 3.51 | 91.9% |
| Nhi khoa | 2 | 17.57 | 6.14 | 3.41 | 89.9% |

## 3. Định biên đề xuất
- **Quầy đăng ký:** 6 quầy giờ cao điểm (cơ sở: 5); thời gian chờ hàng đợi theo mô hình G/G/c ở phương án tối ưu là 0.98 phút.
- **Bác sĩ:** 17 bác sĩ cơ sở; đề xuất 25 bác sĩ trong giờ cao điểm.

| Chuyên khoa | Bác sĩ cơ sở | Bác sĩ tối ưu giờ cao điểm | Chờ bác sĩ dự kiến (phút) | Tổng chờ nối tiếp dự kiến (phút) |
| :--- | ---: | ---: | ---: | ---: |
| Tim mạch | 2 | 3 | 3.10 | 8.95 |
| Da liễu | 2 | 3 | 2.85 | 8.69 |
| Tai Mũi Họng | 2 | 3 | 2.66 | 8.51 |
| Nội tổng quát | 3 | 4 | 3.73 | 9.58 |
| Phụ khoa | 2 | 3 | 2.89 | 8.74 |
| Thần kinh | 2 | 3 | 3.08 | 8.92 |
| Chấn thương chỉnh hình | 2 | 3 | 3.00 | 8.85 |
| Nhi khoa | 2 | 3 | 2.77 | 8.62 |

## 4. So sánh mô phỏng hàng đợi nối tiếp
Mỗi phương án được mô phỏng qua 400 lần lặp. Thời gian chờ gồm cả đăng ký và chờ bác sĩ.

| Phương án | Quầy | Bác sĩ giờ cao điểm | Chờ đăng ký TB (phút) | Chờ bác sĩ TB (phút) | Tổng chờ TB (phút) | Cảnh báo chờ trên 60 phút | Hài lòng dự báo |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nhân sự cơ sở | 5 | 17 | 9.59 | 26.01 | 35.60 | 16.85% | 79.1% |
| Phương án gộp tối ưu | 6 | 25 | 6.03 | 3.02 | 9.05 | 0.01% | 99.7% |
| Tách làn ưu tiên | 3 + 3 | 25 | 8.39 | 3.04 | 11.43 | 0.32% | 98.3% |
| Điều tiết 20% lịch hẹn giờ cao điểm | 5 | 20 | 9.88 | 13.73 | 23.61 | 7.61% | 89.1% |

Các kết quả là ước tính theo giả định mô hình và không thay thế việc xác nhận lịch nhân sự, năng lực phòng khám hoặc các mục tiêu SLA thực tế.

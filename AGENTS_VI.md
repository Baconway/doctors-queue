# AGENTS_VI.md — Hướng Dẫn Tối Ưu Hóa Số Lượng Bác Sĩ & Quầy Dịch Vụ Giờ Cao Điểm

*(Bản tiếng Việt đầy đủ của tài liệu hướng dẫn triển khai chính `AGENTS.md`)*

## 1. Mục Đích Dự Án & Mục Tiêu Cốt Lõi

Dự án này tập trung vào **hoạch định năng lực y tế và tối ưu hóa hàng đợi (healthcare capacity planning & queue optimization)**: xác định số lượng tối ưu **quầy dịch vụ (quầy tiếp đón / đăng ký khám)** và **bác sĩ (kênh khám chuyên khoa theo từng khoa)** cần bố trí trong các khung giờ cao điểm.

Trọng tâm của bài toán tối ưu hóa năng lực phòng khám là sự đánh đổi vận hành cốt lõi giữa hai nhóm chi phí:
- **Chi phí thiếu hụt năng lực (Chi phí chờ đợi — Waiting Cost):** Thời gian chờ khám kéo dài quá mức, ùn ứ tại khu vực sảnh chờ, tỷ lệ cảnh báo trễ (`Delay Alert`) cao, mức độ hài lòng của bệnh nhân sụt giảm, hiện tượng bệnh nhân chùn bước / bỏ về (balking/reneging — rời phòng khám trước khi được khám), và tình trạng kiệt sức của nhân viên y tế do quá tải kéo dài.
- **Chi phí dư thừa năng lực (Chi phí công suất — Capacity Cost):** Chi phí nhân sự / quỹ lương cao, phòng khám chuyên khoa bị bỏ trống dưới công suất, và các quầy tiếp đón nhàn rỗi khi chuyển giao sang khung giờ thấp điểm.

Mục tiêu không phải là triệt tiêu hoàn toàn thời gian chờ đợi—điều đòi hỏi định biên dư thừa gây lãng phí kinh tế—mà là tìm ra **mức phân bổ nhân sự bác sĩ và số quầy dịch vụ tối thiểu** đảm bảo đáp ứng tin cậy các Cam kết Mức Dịch vụ lâm sàng (SLA) cũng như ngưỡng hài lòng của bệnh nhân trong các khung giờ nhu cầu đạt đỉnh.

---

## 2. Luồng Khám Ngoại Trú Hai Giai Đoạn (Kiến Trúc Hàng Đợi Nối Tiếp — Tandem Queue)

Hành trình của một bệnh nhân tại phòng khám đa khoa ngoại trú không phải là một hàng đợi đơn lẻ, mà là một **mạng hàng đợi nối tiếp nhiều giai đoạn (tandem / multi-stage queueing network)**, trong đó đầu ra của giai đoạn thứ nhất đi trực tiếp vào đầu vào của giai đoạn thứ hai:

1. **Giai đoạn 1 — Quầy Tiếp Đón & Đăng Ký Dịch Vụ (Hàng Đợi Quầy Trước / Front-Desk Queue):**
   - **Quy trình:** Bệnh nhân đến phòng khám tại thời điểm `checkin_time`, xếp hàng chờ hoặc được tiếp nhận xử lý thủ tục tại quầy đăng ký trước khi được chuyển lên chuyên khoa khám bệnh tương ứng.
   - **Chỉ số đo lường chính:** `registration_delay_mins` (thời gian trễ ở khâu đăng ký, tính bằng phút).
   - **Các yếu tố vận hành chi phối:** Lưu lượng bệnh nhân đến, kênh đăng ký (`registration_type`: *Walk-in* — đến trực tiếp, *Online* — đặt trực tuyến, *Phone* — đặt qua điện thoại), và độ phức tạp khi xác minh thanh toán / bảo hiểm (`payment_type`: *Cash* — tiền mặt, *Insurance* — bảo hiểm, *Corporate* — bảo lãnh doanh nghiệp).
   - **Đặc tính gộp nguồn lực (Pooling Characteristic):** Các quầy dịch vụ thường là **nguồn lực dùng chung (pooled resources)**—bất kỳ quầy nào cũng có thể làm thủ tục cho bệnh nhân của mọi chuyên khoa, hoặc có thể được phân luồng theo kênh (ví dụ: mở làn nhanh *Express Lane* cho bệnh nhân đã đặt lịch trước qua *Online*/*Phone*, tách biệt với làn đăng ký đầy đủ cho bệnh nhân *Walk-in* hoặc thanh toán *Insurance*/*Corporate*).

2. **Giai đoạn 2 — Khám Bác Sĩ Theo Chuyên Khoa (Các Hàng Đợi Lâm Sàng / Clinical Queues):**
   - **Quy trình:** Sau khi hoàn tất đăng ký, bệnh nhân bước vào hàng đợi của đúng chuyên khoa y tế (`department`) và bác sĩ được phân công hoặc bác sĩ rảnh tiếp theo (`doctor_name`), ngồi chờ cho đến lúc vào phòng khám (`doctor_entry_time`), thực hiện ca tư vấn/khám bệnh (`consultation_duration_mins`) cho tới khi rời phòng khám (`exit_time`).
   - **Chỉ số đo lường chính:** `doctor_wait_mins` (thời gian xếp hàng chờ bác sĩ ở Giai đoạn 2) và `consultation_duration_mins` (thời gian phục vụ khám bệnh ở Giai đoạn 2).
   - **Các yếu tố vận hành chi phối:** Nhu cầu khám riêng của từng chuyên khoa, mức độ phức tạp của ca khám, và số lượng bác sĩ đang trực thực tế tại chuyên khoa đó trong từng ca làm việc `Shift` (*Morning* — Sáng, *Afternoon* — Chiều, *Evening* — Tối).
   - **Đặc tính nguồn lực (Pooling Characteristic):** Khác với quầy tiếp đón, đội ngũ bác sĩ là **nguồn lực chuyên biệt, không thể gộp chung liên khoa (unpooled resources)**. Bác sĩ Tim mạch (*Cardiology*) không thể khám thay phần quá tải của khoa Chấn thương Chỉnh hình (*Orthopedics*) hay Nhi khoa (*Pediatrics*); do đó, Giai đoạn 2 bắt buộc phải được mô hình hóa thành các hệ thống hàng đợi song song độc lập cho từng chuyên khoa.

3. **Sự Liên Kết Toàn Hệ Thống & Hiện Tượng Dịch Chuyển Điểm Nghẽn (Bottleneck Shifting):**
   - **Tổng thời gian chờ đợi:**
     $$\text{Tổng Thời Gian Chờ (\texttt{total\_wait\_mins})} = \text{Trễ Đăng Ký (\texttt{registration\_delay\_mins})} + \text{Chờ Bác Sĩ (\texttt{doctor\_wait\_mins})}$$
   - **Nguyên lý Điểm nghẽn (`Bottleneck_Source`):** Trong một hệ hàng đợi nối tiếp, nếu chỉ tăng năng lực ở Giai đoạn 1 (mở thêm quầy tiếp đón) mà không giải quyết năng lực ở Giai đoạn 2, độ trễ tại quầy lễ tân (`Registration Delay`) sẽ giảm xuống nhưng tốc độ bệnh nhân đổ dồn vào phòng chờ các chuyên khoa sẽ tăng vọt—đơn thuần đẩy điểm nghẽn sang `Doctor Delay` (chờ bác sĩ). Cả hai giai đoạn phải được cân bằng đồng bộ.

---

## 3. Các Khái Niệm Nền Tảng Của Lý Thuyết Hàng Đợi

Để định biên số quầy dịch vụ và lịch trực bác sĩ một cách chặt chẽ về mặt toán học, cần ánh xạ hoạt động vận hành phòng khám sang các biến chuẩn của lý thuyết hàng đợi.

### 3.1 Ký Hiệu Kendall ($A / S / c$)
Các hệ thống hàng đợi được phân loại bằng ký hiệu rút gọn $A / S / c$ (thường mở rộng thành $A / S / c / K / N / D$):
- **$A$ (Arrival Process — Quá trình dòng khách đến):** Mô tả phân phối xác suất của khoảng thời gian giữa hai lượt bệnh nhân đến liên tiếp.
  - $M$ (*Markovian / Poisson*): Bệnh nhân đến ngẫu nhiên và độc lập với tốc độ trung bình $\lambda$, tức khoảng thời gian giữa các lượt đến tuân theo phân phối mũ (Exponential). Đây là mô hình cơ sở tốt cho dòng khách vãng lai (*Walk-in*) không hẹn trước.
  - $G$ (*General — Tổng quát*): Phân phối khoảng thời gian đến tùy ý, cần thiết khi kết hợp lịch hẹn trước với khách vãng lai hoặc khi khách đến theo cụm.
  - $M(t)$ (*Poisson không dừng — Non-stationary Poisson*): Tốc độ bệnh nhân đến $\lambda(t)$ biến thiên có quy luật theo khung giờ trong ngày (`Shift`, `is_peak_hour`) và ngày trong tuần (`day_of_week`).
- **$S$ (Service Time Distribution — Phân phối thời gian phục vụ):** Mô tả thời lượng xử lý thủ tục đăng ký hoặc thời lượng bác sĩ khám bệnh (`consultation_duration_mins`).
  - $M$: Thời gian phục vụ tuân theo phân phối mũ (độ biến thiên cao; dùng làm mốc giải tích cơ sở).
  - $G$: Phân phối thời gian phục vụ tổng quát được đặc trưng bởi kỳ vọng ($1/\mu$) và độ lệch chuẩn ($\sigma_s$). Thời gian khám lâm sàng thực tế thường có ngưỡng tối thiểu chặn dưới và đuôi lệch phải thay vì phân phối mũ thuần túy.
- **$c$ (Number of Parallel Servers — Số kênh phục vụ song song):** Biến quyết định cần tối ưu hóa—là số quầy dịch vụ mở cửa ($c_{\text{reg}}$) ở Giai đoạn 1 hoặc số bác sĩ đang khám tại chuyên khoa $d$ ($c_{\text{doc}, d}$) ở Giai đoạn 2.
- **Quy tắc phục vụ hàng đợi ($D$ — Queue Discipline):** Thông thường là Đến trước - Phục vụ trước (FIFO), mặc dù phòng khám có thể áp dụng quy tắc ưu tiên (ví dụ: ưu tiên bệnh nhân đặt hẹn trước qua *Online*/*Phone* so với khách *Walk-in*, hoặc phân loại cấp cứu).

### 3.2 Các Tham Số Toán Học Cốt Lõi
Xét trong một khung thời gian xác định (ví dụ: khung giờ cao điểm buổi Sáng hoặc buổi Tối) và tại một trạm phục vụ cụ thể (quầy tiếp đón hoặc một chuyên khoa y tế):

| Ký hiệu | Khái niệm | Định nghĩa & Công thức | Ý nghĩa trong Vận hành Phòng khám |
| :--- | :--- | :--- | :--- |
| $\lambda$ | **Tốc độ đến (Arrival Rate)** | Số bệnh nhân đến trên một đơn vị thời gian (bệnh nhân/giờ) | Cường độ nhu cầu đi vào quầy đăng ký hoặc vào một chuyên khoa trong giờ cao điểm |
| $T_s$ | **Thời gian phục vụ trung bình** | Thời lượng trung bình để phục vụ xong 1 bệnh nhân | Thời gian xử lý trung bình tại quầy, hoặc trung bình `consultation_duration_mins` với bác sĩ |
| $\mu$ | **Năng suất phục vụ mỗi kênh** | $\mu = \frac{1}{T_s}$ (ví dụ: $\frac{60}{\text{số phút TB}}$ bệnh nhân/giờ) | Thông lượng tối đa về mặt lý thuyết của **một** bác sĩ hoặc **một** quầy làm việc liên tục |
| $c$ | **Số lượng kênh phục vụ** | Số nguyên dương ($c \in \{1, 2, 3, \dots\}$) | Số quầy đăng ký đang mở hoặc số bác sĩ đang trực khám |
| $a$ | **Tải trọng cung cấp (Offered Load)** | $a = \frac{\lambda}{\mu} = \lambda \cdot T_s$ (đơn vị: *Erlang*) | Công suất liên tục tối thiểu cần có chỉ để cân bằng với khối lượng công việc trung bình đầu vào |
| $\rho$ | **Hiệu suất sử dụng kênh (Utilization)** | $\rho = \frac{\lambda}{c \cdot \mu} = \frac{a}{c}$ | Tỷ lệ thời gian trong giờ cao điểm mà mỗi bác sĩ hoặc quầy thực sự bận phục vụ bệnh nhân |

### 3.3 Điều Kiện Ổn Định & Ngộ Nhận Về Hiệu Suất 100%
Một định luật nền tảng của các hệ thống hàng đợi có bộ đệm không giới hạn là **điều kiện ổn định trạng thái dừng (steady-state stability condition)**:
$$\rho = \frac{\lambda}{c \cdot \mu} < 1 \quad \Longleftrightarrow \quad c > \frac{\lambda}{\mu} = a$$

- **Vì sao hiệu suất 100% thất bại:** Bất cứ khi nào dòng bệnh nhân đến hoặc thời lượng khám bệnh có tính ngẫu nhiên (phương sai > 0), việc vận hành ở mức $\rho = 1.0$ (100% công suất) hoặc sát ngưỡng này sẽ khiến chiều dài hàng đợi và thời gian chờ tăng tiến ra vô cùng.
- **Khúc quanh phi tuyến (Nonlinear Elbow):** Thời gian chờ trung bình tỷ lệ xấp xỉ với hệ số $\frac{\rho}{1 - \rho}$. Khi $\rho$ tăng từ $0.70$ lên $0.85$, hệ số trễ tăng gần gấp đôi; khi tăng từ $0.85$ lên $0.95$, thời gian chờ tiếp tục tăng gấp ba lần nữa.
- **Ngưỡng mục tiêu thực tiễn trong Y tế:** Trong giờ cao điểm, hiệu suất mục tiêu thường cần giữ dưới mức **75%–85%** đối với các nhóm bác sĩ chuyên khoa quy mô nhỏ ($c = 1 \text{ đến } 4$) và **80%–90%** đối với cụm quầy dịch vụ dùng chung quy mô lớn hơn nhằm ngăn chặn hiệu ứng trễ dây chuyền.

### 3.4 Định Luật Little (Little's Law)
Định luật Little luôn đúng cho mọi hàng đợi ổn định, bất kể phân phối xác suất của dòng đến hay thời gian phục vụ:
$$L_q = \lambda \cdot W_q \quad \text{và} \quad L = \lambda \cdot W$$
- $W_q$: Thời gian trung bình một bệnh nhân phải xếp hàng chờ (`registration_delay_mins` hoặc `doctor_wait_mins`).
- $L_q$: Số lượng bệnh nhân trung bình đang ngồi chờ tại sảnh / phòng chờ ở một thời điểm bất kỳ.
- $W = W_q + \frac{1}{\mu}$: Tổng thời gian lưu lại trong giai đoạn đó (chờ + đang được phục vụ).
- $L$: Tổng số bệnh nhân hiện diện trong giai đoạn đó (đang chờ cộng với đang được phục vụ).
- **Ứng dụng vận hành:** Định luật Little kết nối trực tiếp chỉ tiêu thời gian với giới hạn không gian vật lý. Nếu một chuyên khoa đón $\lambda = 20$ bệnh nhân/giờ vào giờ cao điểm và muốn số người ngồi chờ tại sảnh ($L_q$) không vượt quá 10 ghế, thời gian chờ trung bình ($W_q$) bắt buộc phải được giữ ở mức tối đa $10 / 20 = 0.5\text{ giờ}$ (30 phút).

### 3.5 Mô Hình Erlang-C ($M/M/c$) và Xấp Xỉ Kingman ($G/G/c$)
1. **Mô hình Erlang-C ($M/M/c$):**
   - Giả định dòng khách đến tuân theo quá trình Poisson và thời gian phục vụ có phân phối mũ trên $c$ kênh phục vụ song song đồng nhất.
   - Tính chính xác xác suất $P(W_q > 0)$ để một bệnh nhân mới đến thấy cả $c$ bác sĩ/quầy đều đang bận và phải xếp hàng chờ, cũng như kỳ vọng thời gian chờ:
     $$\mathbb{E}[W_q]_{M/M/c} = \frac{P(W_q > 0)}{c \cdot \mu - \lambda}$$
   - Đồng thời cung cấp **xác suất đuôi (tail probability)** bệnh nhân phải chờ vượt quá ngưỡng cam kết SLA $t$:
     $$P(W_q > t) = P(W_q > 0) \cdot e^{-(c\mu - \lambda)t}$$
2. **Công thức xấp xỉ VUT của Kingman ($G/G/c$):**
   - Các ca khám bệnh và giao dịch tại quầy thực tế hiếm khi tuân theo phân phối mũ thuần túy (nơi độ lệch chuẩn bằng đúng trung bình). Phương trình Kingman hiệu chỉnh thời gian chờ $M/M/c$ cho độ biến thiên bất kỳ:
     $$\mathbb{E}[W_q]_{G/G/c} \approx \left(\frac{C_a^2 + C_s^2}{2}\right) \cdot \mathbb{E}[W_q]_{M/M/c}$$
   - Trong đó, $C_a = \frac{\sigma_a}{\text{khoảng cách đến TB}}$ và $C_s = \frac{\sigma_s}{T_s}$ là **Hệ số biến thiên (Coefficient of Variation — CV)** của khoảng thời gian đến và thời gian phục vụ.
   - **Nhận thức cốt lõi (Nguyên lý VUT):** Thời gian chờ là tích số của **V**ariability (Độ biến thiên), **U**tilization (Hiệu suất bận), và **T**ime (Thời lượng phục vụ đơn vị). Ta có thể kéo giảm thời gian chờ giờ cao điểm không chỉ bằng cách tăng thêm bác sĩ/quầy (hạ **U**), mà còn bằng cách chuẩn hóa quy trình (hạ **V**, ví dụ điều tiết lịch hẹn đều đặn hoặc xác thực trước hồ sơ bảo hiểm) hoặc rút ngắn thời gian thao tác trung bình (hạ **T**).

---

## 4. Động Lực Học Giờ Cao Điểm & Đặc Trưng Hóa Nhu Cầu

Tối ưu hóa chuyên biệt cho **giờ cao điểm** đòi hỏi phải xử lý những hiện tượng mà các con số trung bình cả ngày che khuất:

### 4.1 Tính Không Dừng (Non-Stationarity) & Hiệu Ứng Trễ Sau Đỉnh (Peak-Load Lag Effect)
- Lưu lượng bệnh nhân đến phòng khám biến động mạnh giữa các ca trong ngày (`Shift`: *Morning*, *Afternoon*, *Evening*) và tăng vọt trong các khung giờ cao điểm cụ thể (`is_peak_hour = Yes`).
- **Bẫy trung bình cộng (Averaging Trap):** Định biên nhân sự dựa trên tốc độ đến trung bình toàn ngày sẽ dẫn tới thiếu hụt nghiêm trọng vào giờ cao điểm và dư thừa lãng phí vào giờ vắng. Các tham số ($\lambda_{\text{peak}}, \mu_{\text{peak}}$) bắt buộc phải được ước lượng riêng biệt bên trong các khung giờ cao điểm.
- **Tồn đọng quá độ & Độ trễ (Transient Backlog & Lag):** Thời gian chờ bác sĩ (`doctor_wait_mins`) thường đạt đỉnh *muộn hơn* thời điểm tốc độ khách đến (`checkin_time`) bắt đầu giảm. Nếu $\lambda(t)$ tạm thời vượt quá $c \cdot \mu$ vào đầu khung giờ cao điểm, lượng hồ sơ tồn đọng sẽ tích tụ và cần thêm thời gian sau giờ cao điểm để giải phóng hết.

### 4.2 Hiệu Quả Gộp Kênh so với Phân Luồng Nhanh (Đối Với Quầy Dịch Vụ)
- **Lợi thế kinh tế nhờ quy mô (Statistical Pooling):** Một hàng đợi chung duy nhất điều phối vào $c$ quầy luôn tạo ra thời gian chờ trung bình ngắn hơn so với $c$ hàng đợi đơn lẻ tách rời có cùng tổng lưu lượng đến, bởi lẽ bất kỳ quầy nào vừa rảnh có thể lập tức gọi bệnh nhân kế tiếp thay vì ngồi trống trong khi hàng bên cạnh bị ùn tắc.
- **Khi nào nên tách làn (Dedicated Fast Lanes):** Việc gộp chung tất cả vào một hàng chỉ kém tối ưu khi **phương sai thời gian phục vụ ($C_s^2$) chênh lệch cực lớn giữa các nhóm bệnh nhân có thể nhận diện trước**. Chẳng hạn, nếu bệnh nhân *Walk-in* thanh toán bằng *Corporate* hoặc *Insurance* mất thời gian làm thủ tục lâu gấp 3–4 lần so với bệnh nhân đặt lịch *Online* thanh toán *Cash*, việc trộn lẫn hai nhóm khiến một ca xác minh bảo hiểm phức tạp làm nghẽn hàng loạt ca check-in nhanh phía sau. Khi đó, tách riêng các quầy "Làn Check-in Nhanh (*Express Check-In Lane*)" sẽ làm giảm thời gian chờ trung bình toàn cục.

### 4.3 Tính Chi Tiết Theo Chuyên Khoa (Đối Với Bác Sĩ)
- Vì các chuyên khoa y tế (*Orthopedics*, *Gynecology*, *Dermatology*, *General Medicine*, *Pediatrics*, *Cardiology*, *Neurology*, *ENT*) không thể dùng chung bác sĩ, từng khoa phải được tính toán định biên độc lập theo tốc độ bệnh nhân đến giờ cao điểm $\lambda_{d, \text{peak}}$ và phân phối thời lượng khám $T_{s, d}$ của riêng khoa đó.
- Các chuyên khoa quy mô nhỏ ($c_d = 1 \text{ hoặc } 2$ bác sĩ) nhạy cảm với các đợt biến động đột biến hơn rất nhiều so với chuyên khoa Nội tổng quát (*General Medicine*) có quy mô lớn hơn, nên đòi hỏi ngưỡng hiệu suất mục tiêu thấp hơn hoặc cơ chế điều tiết lịch hẹn chặt chẽ hơn trong giờ cao điểm.

---

## 5. Các Khung Tối Ưu Hóa Để Định Biên Bác Sĩ & Quầy Dịch Vụ

Khi xác định số lượng kênh phục vụ nguyên tối ưu $c^*$ trong giờ cao điểm, bốn mô hình tối ưu hóa bổ trợ lẫn nhau được sử dụng:

### 5.1 Tối Ưu Hóa Theo Ràng Buộc Cam Kết Dịch Vụ (SLA / Service-Level Sizing)
Tìm **số lượng kênh phục vụ tối thiểu $c^*$** thỏa mãn đồng thời một hoặc nhiều ràng buộc vận hành trong giờ cao điểm:
1. **Mục tiêu kỳ vọng thời gian chờ:**
   $$\min \, c \quad \text{sao cho} \quad \mathbb{E}[W_q(c)] \le W_{\max}$$
   *(Ví dụ: Giữ trung bình `doctor_wait_mins` $\le 15\text{–}20$ phút và trung bình chờ tại quầy $\le 2\text{–}5$ phút trong giờ cao điểm.)*
2. **Mục tiêu phân vị / xác suất đuôi (Quy tắc 80/20 hoặc 90/30):**
   $$\min \, c \quad \text{sao cho} \quad P(W_q(c) \le \tau) \ge 1 - \alpha$$
   *(Ví dụ: Đảm bảo tối thiểu 90% bệnh nhân giờ cao điểm chờ dưới 25–30 phút, kéo nhóm `60+min` của `Wait_Bucket` và cờ `Delay Alert` xuống dưới 1%–5%.)*
3. **Ngưỡng hài lòng của bệnh nhân (Patient Satisfaction Threshold):**
   Mô hình hóa thực nghiệm mối quan hệ giữa `total_wait_mins` và `patient_satisfied` (*Yes*/*No*) để xác định điểm gãy tới hạn $W_{\text{crit}}$ nơi tỷ lệ hài lòng sụt giảm dưới mục tiêu của phòng khám, từ đó định biên $c^*$ sao cho tổng thời gian chờ giờ cao điểm luôn nằm dưới $W_{\text{crit}}$.

### 5.2 Quy Tắc Định Biên Căn Bậc Hai (Halfin-Whitt QED Regime)
Quy tắc kinh điển của Vận trù học để định biên các hệ thống hàng đợi đa kênh vừa đạt chất lượng dịch vụ cao vừa đạt hiệu suất cao (chế độ Quality-and-Efficiency-Driven — QED):
$$c^* \approx a + \beta \sqrt{a} \quad \text{với } a = \frac{\lambda}{\mu}$$
- **$a$ (Công suất nền — Base Capacity):** Đáp ứng khối lượng công việc trung bình.
- **$\beta \sqrt{a}$ (Công suất dự phòng an toàn — Safety Capacity):** Đệm chống lại biến động ngẫu nhiên trong dòng khách đến và thời gian khám. Hệ số $\beta > 0$ gắn liền với cấp độ chất lượng dịch vụ mong muốn.
- **Bài học quản trị:** Công suất dự phòng an toàn tăng theo **căn bậc hai** của tải trọng chứ không tăng tuyến tính. Nếu nhu cầu giờ cao điểm tăng gấp 4 lần, công suất nền cần tăng gấp 4 ($4a$), nhưng biên độ dự phòng an toàn chỉ cần tăng gấp đôi ($2\beta\sqrt{a}$).

### 5.3 Tối Ưu Hóa Đánh Đổi Chi Phí Kinh Tế (Economic Cost-Tradeoff Optimization)
Khi gán được trọng số tài chính cho chi phí nhân sự và chi phí thiệt hại do bệnh nhân chờ đợi, tìm $c^*$ cực tiểu hóa tổng chi phí kỳ vọng mỗi giờ trong khung cao điểm:
$$\min_{c \in \mathbb{Z}^+} \; \text{TC}(c) = c \cdot C_{\text{server}} + \lambda_{\text{peak}} \cdot \mathbb{E}[W_q(c)] \cdot C_{\text{wait}}$$
- $C_{\text{server}}$: Chi phí vận hành mỗi giờ khi mở thêm 1 quầy dịch vụ hoặc xếp lịch tăng cường thêm 1 bác sĩ giờ cao điểm.
- $C_{\text{wait}}$: Chi phí ước tính cho mỗi giờ-bệnh-nhân chờ đợi (phản ánh tổn thất uy tín, giảm sự hài lòng, hoặc chi phí làm thêm giờ dây chuyền).
- Do $\mathbb{E}[W_q(c)]$ giảm rất mạnh khi bổ sung vài kênh đầu tiên vượt trên ngưỡng tải $a$ rồi dần đi ngang (quy luật lợi ích cận biên giảm dần), hàm $\text{TC}(c)$ là hàm lồi và luôn có điểm cực tiểu toàn cục xác định rõ ràng.

### 5.4 So Sánh Mô Hình Giải Tích và Mô Phỏng Sự Kiện Rời Rạc (DES)
| Tiêu chí | Mô hình Hàng đợi Giải tích ($M/M/c$, $G/G/c$) | Mô phỏng Sự kiện Rời rạc (DES) |
| :--- | :--- | :--- |
| **Phù hợp nhất cho** | Định biên cơ sở nhanh, quét độ nhạy tham số, và thiết lập cận lý thuyết rõ ràng cho từng ca/khoa | Kiểm chứng động lực giờ cao điểm phức tạp, quá trình tích tụ / xả hàng đợi quá độ, và liên kết nối tiếp Giai đoạn 1 $\rightarrow$ Giai đoạn 2 |
| **Giả định** | Giả định tốc độ đến $\lambda$ dừng trong cửa sổ phân tích và hệ thống đạt cân bằng dừng | Xử lý trực tiếp tốc độ đến biến thiên theo thời gian $\lambda(t)$, độ dài ca hữu hạn, phân phối thực nghiệm bất kỳ và phân luồng |
| **Quy trình khuyến nghị** | Dùng **trước tiên** để khoanh vùng số lượng kênh tối ưu ứng viên $c^*$ cho quầy và các khoa | Dùng **bước thứ hai** để kiểm tra sức chịu tải của $c^*$ trước biến động quá độ và phân phối thực tế |

---

## 6. Lộ Trình Triển Khai Trên Dữ Liệu Thực Tế (`data.csv`)

Tập dữ liệu trong kho mã nguồn (`data.csv`) ghi nhận lịch sử lượt khám cấp độ từng bệnh nhân xuyên suốt cả hai giai đoạn của luồng phòng khám. Trước khi mô hình hóa hoặc lập trình, sử dụng ánh xạ khái niệm và lộ trình 4 giai đoạn dưới đây:

### 6.1 Ánh Xạ Các Trường Dữ Liệu Sang Biến Số Hàng Đợi
- **Phân tầng Thời gian & Giờ cao điểm:**
  - `visit_date`, `day_of_week`, `checkin_time`, `Shift` (*Morning*, *Afternoon*, *Evening*), `is_peak_hour` (*Yes*/*No*) xác định các khung thời gian để phân tầng tốc độ đến $\lambda(t)$ và mức độ ùn tắc đỉnh điểm.
- **Tín hiệu Giai đoạn 1 (Quầy Dịch Vụ):**
  - `registration_type` (*Walk-in*, *Online*, *Phone*) và `payment_type` (*Cash*, *Insurance*, *Corporate*) giải thích sự khác biệt mang tính cấu trúc trong thời gian xử lý và độ trễ tại quầy lễ tân.
  - `registration_delay_mins` đo lường tổng thời gian thực nghiệm bệnh nhân trải qua ở Giai đoạn 1 ($W_1$).
  - *Lưu ý về quan hệ thời gian ở Giai đoạn 1:* Quan sát mối liên hệ giữa `checkin_time`, `registration_delay_mins`, `doctor_wait_mins` và `doctor_entry_time` (`doctor_entry_time - checkin_time = total_wait_mins = registration_delay_mins + doctor_wait_mins`). Vì `registration_delay_mins` phản ánh toàn bộ thời gian trôi qua ở Giai đoạn 1 trước khi gia nhập hàng đợi bác sĩ, việc phân tích sự biến thiên của chỉ số này theo kênh đăng ký và hình thức thanh toán là chìa khóa để định biên quầy tiếp đón.
- **Tín hiệu Giai đoạn 2 (Khám Bác Sĩ Chuyên Khoa):**
  - `department` và `doctor_name` định danh các cụm kênh phục vụ chuyên khoa và số lượng bác sĩ trực lịch sử của từng khoa.
  - `doctor_wait_mins` đo lường thời gian chờ thực nghiệm trong hàng đợi Giai đoạn 2 ($W_{q, 2}$).
  - `consultation_duration_mins` (`exit_time - doctor_entry_time`) đo trực tiếp thời gian phục vụ từng ca khám $T_s$, cho phép ước lượng chính xác năng suất phục vụ trung bình $\mu_d = 60 / \overline{T}_{s, d}$ và hệ số biến thiên thời gian khám $C_{s, d}$ cho mỗi chuyên khoa $d$.
- **Các Chỉ Số Đầu Ra & Chuẩn Đối Chiếu SLA:**
  - `total_wait_mins`, `Wait_Bucket` (*0-15 min*, *16-30 min*, *31-60 min*, *60+min*), `Wait_Flag` (*Normal* so với *Delay Alert*), `Bottleneck_Source` (*Doctor Delay* so với *Registration Delay*), và `patient_satisfied` (*Yes*/*No*) cung cấp các mốc SLA thực nghiệm và nhãn điểm nghẽn.

### 6.2 Chuỗi Phân Tích Bốn Giai Đoạn
1. **Giai đoạn 1 — Chẩn Đoán Điểm Nghẽn & Nhu Cầu:**
   - Định lượng tỷ lệ phân bổ trong `Bottleneck_Source` và so sánh `registration_delay_mins` với `doctor_wait_mins` giữa giờ cao điểm (`is_peak_hour = Yes`) và giờ thấp điểm.
   - Lập bảng phân tích `registration_delay_mins` theo tổ hợp `registration_type` $\times$ `payment_type` (xác định mức chênh lệch giữa nhóm *Walk-in* và nhóm đặt trước *Online*/*Phone*).
   - Xác định chính xác ngưỡng thời gian chờ nơi `Wait_Flag` chuyển từ *Normal* sang *Delay Alert* và ngưỡng gãy nơi `patient_satisfied` sụt giảm mạnh.
2. **Giai đoạn 2 — Ước Lượng Tham Số ($\lambda$, $\mu$, $C_s$ và Định Biên Cơ Sở $c_{\text{base}}$):**
   - Với từng `department` và `Shift` (đặc biệt trong khung `is_peak_hour = Yes`), tính trung bình và độ lệch chuẩn của `consultation_duration_mins` để suy ra $\mu_d$ và $C_{s, d}$.
   - Ước lượng tốc độ bệnh nhân đến giờ cao điểm $\lambda_{d, \text{peak}}$ (xử lý cẩn trọng độ bao phủ ngày lịch sử và định nghĩa khung giờ cao điểm trong `data.csv`) và kiểm tra số lượng bác sĩ `doctor_name` khác nhau đang hoạt động tại mỗi khoa.
3. **Giai đoạn 3 — Định Biên Năng Lực Giải Tích ($c^*$):**
   - Tính tải trọng cung cấp $a_d = \lambda_{d, \text{peak}} / \mu_d$ và số kênh ổn định tối thiểu $c_{\min, d} = \lfloor a_d \rfloor + 1$.
   - Áp dụng mô hình Erlang-C và xấp xỉ $G/G/c$ của Kingman (cùng Quy tắc Căn bậc hai Halfin-Whitt và tối ưu hóa chi phí) để xác định số bác sĩ cần thiết $c^*_{\text{doc}, d}$ cho từng khoa và số quầy dịch vụ $c^*_{\text{reg}}$ nhằm loại bỏ tình trạng `Delay Alert` và đạt mục tiêu hài lòng.
4. **Giai đoạn 4 — Mô Phỏng DES & Các Đòn Bẩy Vận Hành Ngoài Tăng Nhân Sự Thuần Túy:**
   - **Phân luồng quầy tiếp đón (Counter Segmentation):** Đánh giá việc tách làn nhanh (*Express Lane*) cho bệnh nhân đã đặt trước *Online* / *Phone* khỏi làn thủ tục đầy đủ cho bệnh nhân *Walk-in* nhằm giảm phương sai chờ ở Giai đoạn 1.
   - **Bố trí ca lệch / ca tăng cường (Shift Staggering):** Chỉ phân bổ các bác sĩ tăng cường đúng vào các khung giờ cao điểm (`is_peak_hour = Yes`) kèm đệm xả hàng thay vì dàn trải ca cố định cả ngày.
   - **Làm phẳng lịch hẹn (Appointment Smoothing):** Dịch chuyển một phần nhu cầu đặt lịch chủ động từ khung giờ cao điểm sang các khung giờ lân cận để giảm độ dồn cục đầu vào ($C_a^2$).

---

## 7. Nguyên Tắc Bắt Buộc Khi Triển Khai Trong Dự Án Này

Khi xây dựng mô hình và đề xuất giải pháp cho bài toán này, luôn tuân thủ 5 nguyên tắc cốt lõi sau:
1. **Tôn Trọng Cấu Trúc Hàng Đợi Nối Tiếp Hai Giai Đoạn:** Tuyệt đối không gộp chung `registration_delay_mins` và `doctor_wait_mins` thành một hàng đợi đơn nhất không phân biệt. Luôn mô hình hóa **Giai đoạn 1 (Quầy dịch vụ)** là hàng đợi lễ tân dùng chung (hoặc phân làn theo kênh) và **Giai đoạn 2 (Bác sĩ)** là các hàng đợi đa kênh song song riêng biệt cho từng chuyên khoa.
2. **Kiểm Tra Điều Kiện Ổn Định Trước Tiên:** Trước khi tính thời gian chờ cho bất kỳ phương án nhân sự $c$ nào trong mô hình giải tích vô hạn bộ đệm, luôn kiểm tra hiệu suất kênh $\rho = \frac{\lambda}{c \cdot \mu} < 1$ trong giờ cao điểm.
3. **Tính Đến Độ Biến Thiên ($C_s$ và $C_a$):** Không chỉ dựa vào phép so sánh trung bình tất định ($\lambda$ so với $c \cdot \mu$). Luôn đưa phương sai thời gian khám từ `consultation_duration_mins` và tính ngẫu nhiên của dòng khách đến vào mô hình.
4. **Phân Biệt Mật Độ Quan Sát Mẫu Với Lưu Lượng Thực Tế Toàn Phòng Khám:** Khi tính $\lambda$ từ nhật ký lịch sử (`data.csv`), cần kiểm tra số ngày khám (`visit_date`) và số giờ cao điểm bao phủ để phân biệt rõ mật độ bản ghi khảo sát mẫu với lưu lượng bệnh nhân thực tế tạo ra mức trễ quan sát được tại định biên cơ sở $c_{\text{base}}$.
5. **Gắn Mọi Khuyến Nghị Với Các Chỉ Số Kết Quả Đo Lường Được:** Mọi khuyến nghị công suất phải neo trực tiếp vào các thước đo SLA cụ thể của bài toán: kéo giảm `total_wait_mins`, triệt tiêu cảnh báo `Delay Alert` (`Wait_Flag`), đưa các lượt khám ra khỏi nhóm `60+min` (`Wait_Bucket`), và nâng cao tỷ lệ hài lòng `patient_satisfied`.

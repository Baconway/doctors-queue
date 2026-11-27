# SECONDARY_IMPLEMENTATION_GUIDE_VI.md — Tối Ưu Hóa Số Lượng Bác Sĩ & Quầy Dịch Vụ Giờ Cao Điểm Bằng Chuỗi Markov Thời Gian Rời Rạc (DTMC)

*(Bản tiếng Việt đầy đủ của tài liệu hướng dẫn triển khai thứ hai `SECONDARY_IMPLEMENTATION_GUIDE.md`, phát triển và mở rộng từ `other-implementation/`)*

## 1. Mục Đích, Nguồn Gốc & Đối Chiếu Phương Pháp Luận

Tài liệu hướng dẫn này chuyển hóa và mở rộng phương pháp luận tham chiếu trong thư mục `other-implementation/` (*"Mô hình hàng đợi vào giờ cao điểm bằng Chuỗi Markov thời gian rời rạc — Discrete-Time Markov Chain (DTMC)"*)—vốn được thiết lập ban đầu cho bài toán một quầy thu ngân giờ cao điểm—thành một khung tối ưu hóa năng lực mạng hàng đợi hai giai đoạn hoàn chỉnh cho bài toán phòng khám đa khoa ngoại trú và tập dữ liệu lịch sử lượt khám (`data.csv`).

### 1.1 Cách Tiếp Cận DTMC Bổ Trợ Cho `AGENTS.md` Như Thế Nào
Trong khi `AGENTS.md` mô hình hóa ùn tắc phòng khám giờ cao điểm bằng **các công thức hàng đợi giải tích thời gian liên tục** ($M/M/c$ Erlang-C, xấp xỉ VUT $G/G/c$ của Kingman, quy tắc căn bậc hai Halfin-Whitt) kết hợp với Mô phỏng Sự kiện Rời rạc (DES), khung phương pháp thứ hai này rời rạc hóa các khung giờ cao điểm thành những bước vi phân đều nhau $\Delta t$ và mô hình hóa mỗi trạm phục vụ như một **chuỗi Markov sinh - tử thời gian rời rạc có không gian trạng thái hữu hạn**.

| Tiêu chí đối chiếu | Hướng dẫn Chính (`AGENTS.md` / `AGENTS_VI.md`) | Hướng dẫn Thứ hai (`SECONDARY_IMPLEMENTATION_GUIDE_VI.md` / DTMC) |
| :--- | :--- | :--- |
| **Miền thời gian** | Thời gian liên tục $t \in \mathbb{R}_{\ge 0}$ | Các bước thời gian rời rạc $t \in \{0, 1, 2, \dots, K\}$ có độ rộng $\Delta t$ |
| **Không gian sảnh chờ / Bộ đệm** | Bộ đệm chờ không giới hạn ($S = \{0, 1, 2, \dots\}$) | Sức chứa vật lý hữu hạn tường minh $S = \{0, 1, \dots, N\}$ (giới hạn sảnh hoặc số ghế chờ) |
| **Chế độ quá tải đỉnh điểm ($\lambda \ge c\mu$)** | Công thức trạng thái dừng phân kỳ ($\rho \ge 1 \implies W_q \to \infty$); bắt buộc dùng mô phỏng DES | Luôn tồn tại phân phối dừng duy nhất $\pi$ ($\pi P = \pi$), định lượng trực tiếp **xác suất đầy sảnh / mất khách ($\pi_N$)** ngay cả khi $p > c \cdot q$ |
| **Độ trễ quá độ sau đỉnh (Peak Lag)** | Mô phỏng bằng lịch sự kiện ngẫu nhiên (DES) | Tính **giải tích tất định chính xác** từng bước qua phép nhân ma trận $\pi^{(t+1)} = \pi^{(t)} P$ xuyên suốt ca cao điểm Sáng (`09:00–11:00`) và Tối (`17:00–19:00`) |
| **Quy tắc kích hoạt kênh dự phòng** | Định biên tĩnh theo ca $c^*$ & điều tiết lịch hẹn | Quy tắc **ngưỡng xác suất đuôi theo trạng thái** tường minh (ví dụ: mở thêm quầy phụ hoặc gọi bác sĩ dự phòng nếu $\sum_{i=c+K_{\text{trig}}+1}^{N} \pi_i > \alpha$) |

---

## 2. Chuyển Đổi Mô Hình Thu Ngân DTMC Sang Mạng Phòng Khám Hai Giai Đoạn

Trong `other-implementation/`, một nhân viên thu ngân duy nhất phục vụ dòng khách đến trong không gian xếp hàng giới hạn $N$. Để giải quyết bài toán định biên phòng khám đa khoa trên `data.csv` đúng với bản chất vận hành y tế, mô hình DTMC gốc được mở rộng theo hai chiều cấu trúc:

1. **Tổng Quát Hóa Đa Kênh Phục Vụ Song Song ($c \ge 1$):**
   - **Giai đoạn 1 (Quầy Tiếp Đón & Đăng Ký Khám):** $c_{\text{reg}}$ quầy dịch vụ song song dùng chung (hoặc tách thành cụm quầy *Express* cho khách đặt trước và cụm quầy *Walk-in*) cùng chia sẻ sảnh lễ tân có sức chứa tối đa $N_{\text{reg}}$ bệnh nhân.
   - **Giai đoạn 2 (Khám Bác Sĩ Chuyên Khoa):** Tám mô hình con DTMC chuyên biệt, hoàn toàn độc lập—tương ứng với 8 chuyên khoa trong `data.csv` (*Cardiology*, *Dermatology*, *ENT*, *General Medicine*, *Gynecology*, *Neurology*, *Orthopedics*, *Pediatrics*)—mỗi khoa có $c_{\text{doc}, d}$ bác sĩ khám song song và sức chứa phòng chờ chuyên khoa tối đa $N_d$ bệnh nhân.

2. **Liên Kết Nối Tiếp Giai Đoạn 1 $\rightarrow$ Giai Đoạn 2 (Tandem Coupling):**
   - Mọi bệnh nhân bước vào hàng đợi bác sĩ ở Giai đoạn 2 đều phải hoàn tất đăng ký ở Giai đoạn 1 mà không bị dội ra do sảnh lễ tân quá tải.
   - Nếu Giai đoạn 1 có xác suất khách đến trong mỗi bước là $p_{\text{reg}} = \Lambda_{\text{peak}} \Delta t_{\text{hr}}$ và xác suất đầy sảnh là $\pi_{N_{\text{reg}}}^{(1)}$, thì **thông lượng đầu ra thực tế đã thông qua lễ tân** đi vào Giai đoạn 2 là:
     $$\Lambda_{\text{cleared}} = \frac{p_{\text{reg}}}{\Delta t_{\text{hr}}}\left(1 - \pi_{N_{\text{reg}}}^{(1)}\right)$$
   - Chuyên khoa $d$ nhận tỷ trọng nhu cầu $w_d = \lambda_{d, \text{peak}} / \Lambda_{\text{peak}}$ từ luồng bệnh nhân đã làm xong thủ tục, tạo ra xác suất bệnh nhân mới vào chuyên khoa $d$ trong mỗi bước $\Delta t$:
     $$p_d = w_d \cdot p_{\text{reg}} \left(1 - \pi_{N_{\text{reg}}}^{(1)}\right)$$
   - Tổng thời gian chờ đợi của bệnh nhân trên toàn mạng nối tiếp bằng tổng độ trễ của cả hai giai đoạn:
     $$\text{Tổng Thời Gian Chờ (\texttt{total\_wait\_mins})} = \text{Trễ Đăng Ký (\texttt{registration\_delay\_mins})} + \text{Chờ Bác Sĩ (\texttt{doctor\_wait\_mins})}$$

---

## 3. Cấu Trúc Toán Học Chi Tiết Của Mô Hình DTMC Giờ Cao Điểm

### 3.1 Rời Rạc Hóa Thời Gian & Các Giả Định Cơ Bản Trong Giờ Cao Điểm
Xét một khung giờ cao điểm có độ dài $T_{\text{peak}}$ (trong `data.csv`, **Cao điểm Sáng** kéo dài từ `09:00–11:00` và **Cao điểm Tối** kéo dài từ `17:00–19:00`, tức $T_{\text{peak}} = 2\text{ giờ} = 7{,}200\text{ giây}$ mỗi ca):

1. **Chia nhỏ bước thời gian ($\Delta t$):**
   Chia khung giờ cao điểm thành $K = T_{\text{peak}} / \Delta t$ bước thời gian nhỏ bằng nhau có độ dài $\Delta t$ (ví dụ: $\Delta t = 5\text{ giây}$ cho các chuyên khoa Giai đoạn 2, và $\Delta t = 3\text{ giây}$ cho cụm quầy lễ tân Giai đoạn 1 có lưu lượng tổng cao hơn).
   - Khoảng $\Delta t$ được chọn đủ nhỏ để xác suất có từ 2 bệnh nhân trở lên cùng đến hoặc cùng hoàn tất phục vụ trong một bước là vô cùng bé bậc hai $O(\Delta t^2) \approx 0$, đồng thời thỏa mãn nghiêm ngặt điều kiện xác suất đơn bước:
     $$0 < p < 1 \quad \text{và} \quad 0 < c \cdot q < 1$$
2. **Dòng bệnh nhân đến Bernoulli ($p$):**
   Với tốc độ bệnh nhân đến giờ cao điểm $\lambda$ (bệnh nhân/giờ) và bước thời gian quy đổi ra giờ ($\Delta t_{\text{hr}} = \Delta t_{\text{sec}} / 3600$):
   $$p = \lambda \cdot \Delta t_{\text{hr}}$$
   là xác suất có **đúng 1 bệnh nhân mới** bước vào trạm trong một bước $\Delta t$ (và $1 - p$ là xác suất không có bệnh nhân mới nào đến).
3. **Xác suất hoàn tất phục vụ phụ thuộc trạng thái với đa kênh ($q_i$):**
   Với thời gian phục vụ trung bình một ca là $T_s$ (phút), năng suất phục vụ một kênh theo giờ là $\mu = 60 / T_s$, nên xác suất **1 kênh đang bận** hoàn tất phục vụ cho 1 bệnh nhân trong bước $\Delta t$ là:
   $$q = \mu \cdot \Delta t_{\text{hr}}$$
   Khi trong trạm đang có $i$ bệnh nhân và có $c$ kênh phục vụ song song (quầy hoặc bác sĩ), số kênh thực sự đang làm việc đồng thời là $\min(i, c)$, dẫn tới xác suất hoàn tất phục vụ hiệu dụng trong bước $\Delta t$ là:
   $$q_i = \min(i, c) \cdot q \quad \text{với } i \in \{0, 1, \dots, N\}$$
   *(Lưu ý: Khi đặt $c = 1$, công thức thu về chính xác $q_i = q$ với mọi $i \ge 1$ như mô hình một thu ngân trong `other-implementation/`.)*
4. **Sức chứa tối đa hữu hạn ($N$) & Biên chặn quá tải:**
   Mỗi trạm có sức chứa tối đa $N \ge c$ người (bao gồm tối đa $c$ bệnh nhân đang làm thủ tục/đang khám và tối đa $N - c$ bệnh nhân đang ngồi xếp hàng chờ). Nếu một bệnh nhân mới đến đúng lúc $X_t = N$ và không có ca nào hoàn tất trong bước đó, hệ thống không thể vượt quá $N$ nên lượt khách dư thừa sẽ bị chặn / rời hàng đợi (balking/overflow).

---

### 3.2 Không Gian Trạng Thái ($S$)
Gọi $X_t$ là tổng số bệnh nhân có mặt tại trạm phục vụ (sảnh lễ tân Giai đoạn 1 hoặc chuyên khoa $d$ ở Giai đoạn 2) tại bước thời gian thứ $t \in \{0, 1, 2, \dots\}$. Không gian trạng thái là tập hữu hạn:
$$S = \{0, 1, 2, \dots, N\}$$
- **$X_t = 0$:** Trạm hoàn toàn trống, cả $c$ quầy / bác sĩ đều đang rảnh.
- **$X_t = i$ ($1 \le i \le c$):** Có $i$ bệnh nhân đang được phục vụ trực tiếp, $0$ bệnh nhân phải ngồi chờ, và còn $c - i$ kênh đang rảnh.
- **$X_t = i$ ($c < i < N$):** Cả $c$ kênh đều đang bận phục vụ và có $i - c$ bệnh nhân đang xếp hàng chờ đến lượt.
- **$X_t = N$:** Trạm đã đầy cứng công suất vật lý ($c$ người đang khám/làm thủ tục + $N - c$ người ngồi kín ghế chờ); khách mới đến có nguy cơ bỏ đi hoặc phải chuyển luồng dự phòng.

---

### 3.3 Xác Suất Chuyển Trạng Thái (Quá Trình Sinh - Tử Rời Rạc)
Tại mỗi bước thời gian $\Delta t$, trạng thái $i$ chỉ có thể chuyển sang trạng thái lân cận ($i + 1$, $i - 1$) hoặc giữ nguyên ($i$) theo sơ đồ quá trình sinh - tử rời rạc:

1. **Từ trạng thái trống ($i = 0$, với $q_0 = 0$):**
   - **Tăng lên 1 ($0 \to 1$):** Có 1 bệnh nhân mới đến:
     $$P_{0, 1} = p$$
   - **Giữ nguyên trạng thái trống ($0 \to 0$):** Không có bệnh nhân nào đến:
     $$P_{0, 0} = 1 - p$$

2. **Từ các trạng thái trung gian ($1 \le i \le N - 1$, với $q_i = \min(i, c) \cdot q$):**
   - **Tăng thêm 1 bệnh nhân ($i \to i + 1$):** Xảy ra khi có 1 bệnh nhân mới đến **VÀ** chưa có kênh đang bận nào hoàn tất phục vụ:
     $$P_{i, i+1} = p(1 - q_i)$$
   - **Giảm đi 1 bệnh nhân ($i \to i - 1$):** Xảy ra khi không có bệnh nhân mới đến **VÀ** có 1 bệnh nhân hiện tại vừa hoàn tất phục vụ:
     $$P_{i, i-1} = (1 - p)q_i$$
   - **Giữ nguyên số lượng bệnh nhân ($i \to i$):** Xảy ra khi (không ai mới đến và chưa ai xong) **HOẶC** (có 1 người mới đến đồng thời vừa có 1 người khám/làm thủ tục xong):
     $$P_{i, i} = (1 - p)(1 - q_i) + p q_i$$

3. **Từ trạng thái đầy công suất ($i = N$, với $q_N = c \cdot q$):**
   Do số lượng người trong trạm không thể vượt quá $N$:
   - **Giảm đi 1 bệnh nhân ($N \to N - 1$):** Không có bệnh nhân mới đến và 1 bệnh nhân hoàn tất phục vụ:
     $$P_{N, N-1} = (1 - p)q_N$$
   - **Giữ nguyên ở mức đầy ($N \to N$):** Tất cả các trường hợp còn lại:
     $$P_{N, N} = 1 - (1 - p)q_N$$

Mọi hàng của ma trận $P$ đều không âm (vì $0 < p < 1$ và $0 < c \cdot q < 1$) và có tổng xác suất bằng đúng $1$:
$$P_{i, i-1} + P_{i, i} + P_{i, i+1} = (1-p)q_i + (1-p)(1-q_i) + pq_i + p(1-q_i) = (1-p) + p = 1$$

---

### 3.4 Ma Trận Xác Suất Chuyển Ba Đường Chéo ($P$)
Tập hợp các xác suất chuyển trạng thái trên tạo thành ma trận vuông $P$ cấp $(N+1) \times (N+1)$ dạng **ba đường chéo (tridiagonal stochastic matrix)**:

$$P = \begin{pmatrix}
1 - p & p & 0 & 0 & \cdots & 0 \\
(1-p)q_1 & (1-p)(1-q_1) + pq_1 & p(1-q_1) & 0 & \cdots & 0 \\
0 & (1-p)q_2 & (1-p)(1-q_2) + pq_2 & p(1-q_2) & \cdots & 0 \\
\vdots & \vdots & \ddots & \ddots & \ddots & \vdots \\
0 & 0 & \cdots & (1-p)q_{N-1} & (1-p)(1-q_{N-1}) + pq_{N-1} & p(1-q_{N-1}) \\
0 & 0 & \cdots & 0 & (1-p)q_N & 1 - (1-p)q_N
\end{pmatrix}$$

---

## 4. Phân Tích Hiệu Năng Giờ Cao Điểm: Phân Phối Dừng ($\pi$) & Quá Độ ($\pi^{(t)}$)

### 4.1 Vector Phân Phối Dừng $\pi$
Vì không gian trạng thái $S = \{0, \dots, N\}$ hữu hạn và ma trận $P$ tối giản, phi tuần hoàn khi $0 < p < 1$ và $0 < c \cdot q < 1$, chuỗi Markov **luôn tồn tại duy nhất một vector phân phối dừng** $\pi = (\pi_0, \pi_1, \dots, \pi_N)$—**kể cả trong trường hợp giờ cao điểm lưu lượng đến vượt quá năng lực phục vụ ($p > c \cdot q$)**—thỏa mãn hệ phương trình:
$$\pi P = \pi \quad \text{và} \quad \sum_{i=0}^{N} \pi_i = 1$$

Bên cạnh việc giải trực tiếp hệ phương trình đại số tuyến tính $\pi (P - I) = 0$ kết hợp điều kiện chuẩn hóa $\sum_{i=0}^{N} \pi_i = 1$ bằng khử Gauss, cấu trúc sinh - tử ba đường chéo còn cho phép tính nghiệm tường minh qua phương trình cân bằng chi tiết ($\pi_i P_{i, i+1} = \pi_{i+1} P_{i+1, i}$):
$$\pi_1 = \frac{p}{(1 - p)q_1} \pi_0, \qquad \pi_i = \pi_{i-1} \cdot \frac{p(1 - q_{i-1})}{(1 - p)q_i} \quad (i = 2, \dots, N)$$
với $\pi_0 = \left(1 + \sum_{i=1}^{N} \prod_{k=1}^{i} \frac{P_{k-1, k}}{P_{k, k-1}}\right)^{-1}$. Việc đối chiếu chéo nghiệm khử Gauss và nghiệm truy hồi cân bằng chi tiết giúp kiểm chứng độ chính xác số học tới cấp độ sai số máy ($< 10^{-14}$).

### 4.2 Diễn Biến Quá Độ Theo Từng Bước Trong Khung Giờ Cao Điểm $\pi^{(t)}$
Một đợt cao điểm kéo dài 2 giờ (`09:00–11:00` hoặc `17:00–19:00`) trên thực tế bắt đầu từ nền lưu lượng thấp điểm trước đó và để lại hàng đợi tồn đọng sau khi hết giờ cao điểm. Xuất phát từ phân phối đầu kỳ $\pi^{(0)}$ (trạng thái dừng của giờ thấp điểm liền kề), phân phối xác suất trạng thái chính xác sau từng bước thời gian $t$ được tính bằng:
$$\pi^{(t+1)} = \pi^{(t)} P_{\text{peak}} \quad (t = 0, 1, \dots, K_{\text{peak}} - 1)$$
Và tiếp nối sang khung giờ hồi phục sau cao điểm:
$$\pi^{(t+1)} = \pi^{(t)} P_{\text{off-peak}} \quad (t = K_{\text{peak}}, \dots, K_{\text{peak}} + K_{\text{recovery}} - 1)$$
Phương pháp này lượng hóa chính xác **quá trình tích tụ hàng đợi lúc vào đỉnh và độ trễ xả tồn đọng sau giờ cao điểm** mà không bị nhiễu ngẫu nhiên.

### 4.3 Bảng Các Chỉ Số Vận Hành Cốt Lõi Suy Ra Từ Vector $\pi$

| Chỉ số đánh giá vận hành | Công thức tính DTMC (Đa kênh $c \ge 1$) | Trường hợp riêng 1 kênh ($c = 1$) | Ý nghĩa thực tế tại Phòng khám |
| :--- | :--- | :--- | :--- |
| **Xác suất trạm quá tải / đầy cứng** | $\pi_N$ | $\pi_N$ | Tỷ lệ thời gian sảnh lễ tân hoặc phòng chờ chuyên khoa đầy kịch trần $N$, gây mất bệnh nhân mới |
| **Tỷ lệ thời gian có ít nhất 1 kênh bận** | $1 - \pi_0$ | $1 - \pi_0$ | Tỷ lệ thời gian trạm không rơi vào trạng thái rảnh hoàn toàn |
| **Hiệu suất bình quân mỗi nhân sự ($\rho_{\text{eff}}$)** | $\frac{1}{c}\sum_{i=0}^{N} \min(i, c)\pi_i$ | $1 - \pi_0$ | Tỷ lệ thời gian làm việc thực tế trung bình của mỗi quầy hoặc mỗi bác sĩ trong ca cao điểm |
| **Xác suất tất cả kênh đều bận** | $P_{\text{busy}} = \sum_{i=c}^{N} \pi_i$ | $1 - \pi_0$ | Xác suất toàn bộ $c$ quầy / bác sĩ đang bận phục vụ cùng lúc |
| **Số bệnh nhân trung bình tại trạm ($L$)** | $L = \sum_{i=0}^{N} i \cdot \pi_i$ | $\sum_{i=0}^{N} i \cdot \pi_i$ | Độ dài trung bình của tổng số người hiện diện (cả đang khám lẫn đang ngồi chờ) |
| **Số bệnh nhân xếp hàng chờ trung bình ($L_q$)** | $L_q = \sum_{i=c}^{N} (i - c)\pi_i = L - \overline{B}$ | $L - (1 - \pi_0)$ | Số người trung bình đang ngồi ghế chờ trước khi được gọi vào quầy / phòng bác sĩ |
| **Thông lượng tiếp nhận hiệu dụng ($\lambda_{\text{eff}}$)** | $\lambda_{\text{eff}} = \frac{p}{\Delta t_{\text{hr}}}(1 - \pi_N)$ | $\frac{p}{\Delta t_{\text{hr}}}(1 - \pi_N)$ | Số bệnh nhân/giờ thực tế vào được hệ thống mà không bị dội ra do đầy sảnh |
| **Thời gian chờ trung bình ($W_q$)** | $W_q = \frac{L_q}{\lambda_{\text{eff}}}$ *(hoặc $\approx \frac{L_q}{p/\Delta t_{\text{hr}}}$ khi $\pi_N \approx 0$)* | $\approx \frac{L - (1 - \pi_0)}{p / \Delta t_{\text{hr}}}$ | Thời gian trung bình một bệnh nhân phải ngồi xếp hàng trước khi gặp nhân viên / bác sĩ |
| **Xác suất hàng đợi vượt ngưỡng $k$ người** | $P(L_q > k) = \sum_{i=c+k+1}^{N} \pi_i$ | $\sum_{i=k+2}^{N} \pi_i$ | Xác suất số người đứng/ngồi chờ vượt quá $k$ người (dùng làm ngưỡng kích hoạt quầy/bác sĩ phụ) |

---

## 5. Tối Ưu Hóa Định Biên & Cơ Chế Mở Thêm Quầy / Bác Sĩ Dự Phòng

### 5.1 Định Biên Tĩnh Tối Ưu Trong Giờ Cao Điểm ($c^*$)
Đối với Giai đoạn 1 ($c_{\text{reg}}$) và từng chuyên khoa $d$ ở Giai đoạn 2 ($c_{\text{doc}, d}$), chọn **số kênh nguyên nhỏ nhất $c^*$** thỏa mãn đồng thời 4 ràng buộc SLA rút ra từ `data.csv` và `other-implementation/`:
1. **Ràng buộc chống tràn sảnh / mất khách:** $\pi_N(c) \le 0.005$ (xác suất đầy sảnh dưới $0.5\%$).
2. **Ràng buộc xác suất đuôi độ dài hàng đợi (từ Mục 6 của `other-implementation/`):**
   $$P(L_q > K_{\text{thresh}}) = \sum_{i = c + K_{\text{thresh}} + 1}^{N} \pi_i(c) \le 0.20 \quad (\text{với ngưỡng } K_{\text{thresh}} = 5\text{ bệnh nhân đang chờ})$$
3. **Ràng buộc Ngưỡng hài lòng & Chống cảnh báo trễ (từ phân tích thực nghiệm `data.csv`):**
   Kiểm tra dữ liệu `data.csv` cho thấy hai ngưỡng gãy rõ rệt:
   - `patient_satisfied == 'Yes'` đạt **100.0%** khi `total_wait_mins <= 39` phút, nhưng sụt giảm đột ngột xuống **~40.6%** ngay khi `total_wait_mins >= 40` phút.
   - `Wait_Flag == 'Delay Alert'` (`Wait_Bucket == '60+min'`) xuất hiện chính xác khi `total_wait_mins > 60` phút.
   Vì vậy, tổng thời gian chờ kỳ vọng nối tiếp hai giai đoạn phải thỏa mãn $W_{1}(c^*_{\text{reg}}) + W_{q, 2, d}(c^*_{\text{doc}, d}) \le 30\text{ phút}$ (tạo biên an toàn tối thiểu 9 phút dưới mốc sập hài lòng 39 phút và triệt tiêu hoàn toàn nguy cơ vượt 60 phút).
4. **Ràng buộc hiệu suất bền vững:** Hiệu suất bình quân mỗi kênh $\rho_{\text{eff}}(c^*) \le 0.85$ đối với quầy dịch vụ Giai đoạn 1 và $\rho_{\text{eff}}(c^*) \le 0.80$ đối với bác sĩ chuyên khoa Giai đoạn 2.

### 5.2 Cơ Chế Mở Thêm Quầy / Bác Sĩ Phụ Động Theo Ngưỡng Trạng Thái ($P_{\text{dyn}}$)
Theo đúng tinh thần Mục 6 trong `other-implementation/` (*"Cơ chế mở thêm quầy phụ"*), thay vì duy trì cứng toàn bộ $c^*$ kênh suốt ca khi lưu lượng dao động, phòng khám có thể bố trí $c_{\text{base}}$ kênh cố định và giữ $c_{\text{backup}}$ kênh dự phòng (nhân viên hành chính đa nhiệm cho Giai đoạn 1, hoặc bác sĩ trực tăng cường / khám từ xa cho Giai đoạn 2) vận hành theo **ma trận chuyển trạng thái phụ thuộc ngưỡng $P_{\text{dyn}}$**:
- Khi $i \le c_{\text{base}} + K_{\text{trig}}$: số kênh hoạt động tối đa là $c_{\text{base}}$, nên $q_i = \min(i, c_{\text{base}}) \cdot q$.
- Khi $i > c_{\text{base}} + K_{\text{trig}}$: lập tức kích hoạt thêm kênh dự phòng, nâng xác suất hoàn tất phục vụ lên $q_i = \min(i, c_{\text{base}} + c_{\text{backup}}) \cdot q$.

Vì $P_{\text{dyn}}$ vẫn là một ma trận DTMC ba đường chéo hợp lệ trên tập trạng thái $S = \{0, \dots, N\}$, ta giải được chính xác phân phối dừng $\pi_{\text{dyn}}$, tỷ lệ thời gian phải huy động nhân sự dự phòng $\sum_{i > c_{\text{base}} + K_{\text{trig}}} \pi_{\text{dyn}, i}$, và thời gian chờ kỳ vọng $W_{q, \text{dyn}}$!

---

## 6. Lộ Trình Triển Khai Bốn Giai Đoạn Bằng DTMC Trên `data.csv`

1. **Giai đoạn 1 — Trích Xuất Ngưỡng Thực Nghiệm & Hiệu Chuẩn Lưu Lượng (`data.csv`):**
   - Tách khung Cao điểm Sáng (`09:00–11:00`) và Cao điểm Tối (`17:00–19:00`), xác minh quy tắc `Wait_Flag` (`> 60 phút`) và điểm gãy `patient_satisfied` (`<= 39 phút`), đồng thời hiệu chuẩn tốc độ bệnh nhân đến quy mô toàn phòng khám $\lambda_{d, \text{peak}}$ và $\Lambda_{\text{peak}}$ từ số bác sĩ cơ sở $c_{\text{base}, d}$ và thời gian chờ quan sát được.
2. **Giai đoạn 2 — Rời Rạc Hóa ($\Delta t$) & Chẩn Đoán DTMC Hiện Trạng:**
   - Lựa chọn $\Delta t$ đảm bảo $p < 1$ và $c_{\max} q < 1$; thiết lập các ma trận ba đường chéo $(N+1) \times (N+1)$ cho Giai đoạn 1 (gộp chung và phân làn *Express* / *Walk-in*) cùng toàn bộ 8 chuyên khoa Giai đoạn 2 ở cấu hình hiện trạng $c_{\text{base}}$.
   - Định lượng xác suất tràn phòng chờ ($\pi_N$), rủi ro hàng đợi dài $P(L_q > 5)$ và tổng thời gian chờ nối tiếp.
3. **Giai đoạn 3 — Định Biên Đa Kênh DTMC ($c^*$), Kiểm Thử Quá Tải & Quy Tắc Dự Phòng Động:**
   - Quét $c \in \{c_{\text{base}}, \dots, c_{\max}\}$ trên toàn mạng DTMC nối tiếp để tìm cấu hình tĩnh tối ưu $c^*$, kiểm thử sức chịu tải khi lưu lượng tăng đột biến 125% ($p > c_{\text{base}} q$), và đánh giá chính sách mở quầy / gọi bác sĩ phụ theo ngưỡng ($P_{\text{dyn}}$).
4. **Giai đoạn 4 — Lan Truyền Ma Trận Quá Độ & Mô Phỏng Quỹ Đạo Markov Thời Gian Rời Rạc:**
   - Tính lan truyền $\pi^{(t+1)} = \pi^{(t)} P$ qua các giai đoạn trước cao điểm, 2 giờ cao điểm và 1 giờ hồi phục sau cao điểm, kết hợp mô phỏng Monte Carlo các quỹ đạo mẫu rời rạc để vẽ biểu đồ diễn biến hàng đợi và đối chiếu chéo với kết quả của `AGENTS.md`.

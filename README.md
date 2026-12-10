<<<<<<< HEAD
# POV — Place of Views

**POV (Place of Views)** is a Python + Streamlit movie ticket booking web application that scrapes **live BookMyShow** movies, showtimes, and real-time seat layouts, maps every seat into a **3D WebGL Cinema Auditorium (Three.js)**, and lets you preview the exact **eye-level Point of View (POV)** from any seat you choose before confirming your booking.

---

## Key Features

### 1. Live BookMyShow Data Scraping
- **All Indian Cities & Locations**: Live city catalog with quick-pick popular cities (Coimbatore, Chennai, Bengaluru, Mumbai, Hyderabad, Delhi-NCR, Kochi, Pune, Kolkata, Madurai, Salem, Tiruchirappalli) plus search across 2,000+ cities.
- **Live BookMyShow Categories**:
  - **🎬 Movies**: Real-time city movie listings enriched with banners, genres, languages, durations, censor ratings, synopses, and YouTube trailer IDs.
  - **🏟️ Sports & Stadiums**: Live cricket/sports stadium matches (including BookMyShow's real aerial stand & bay polygons, pitch view, and open seat row previews).
  - **🎤 Concerts & Events / 🎭 Plays & Theatre**: Live concerts, stage shows, and theatre productions with real zone pricing and 3D stage views.
- **Full Showtime Options**:
  - Format & language switcher (`2D`, `3D`, `IMAX`, `Dolby Atmos`, etc. via `ChildEvents`).
  - Interactive show date strip (`ShowDatesArray`).
  - Filters for cinema name, time of day (`Morning`, `Afternoon`, `Evening`, `Night`), price range, and Dolby Atmos / M-Ticket availability.
  - Real-time availability indicators (`Available`, `Fast Filling`, `Almost Full`, `Sold Out`) and per-tier pricing.
- **Exact Live Seat Alignment**: Decrypts BookMyShow's real-time `GETSEATLAYOUT` response (AES-256-CBC) preserving every price tier, row label, seat number, aisle/gangway gap, empty spacer row, and seat status (`Available`, `Bestseller`, `Accessible`, `Sold`).

### 2. Interactive 3D Seat Perspective & Optical Scoring
- **Seat POV vs. Hall 3D Toggle**:
  - **👁 Seat Mode**: Places the camera at exact seated eye height (`(x, eyeY, z)`) looking at the cinema screen, with smooth drag-to-look-around inertia and scroll-to-zoom FOV.
  - **🧊 Hall Mode**: 360° orbitable 3D overview of the full stadium-raked auditorium.
- **✨ Clear View Mode**: Makes rows strictly in front of your active seat semi-translucent and projects optical sightline rays to the screen corners for an unobstructed view.
- **🔥 POV Optical Heatmap & Scoring (0–100)**: Scores every seat using horizontal off-axis angle, vertical neck-tilt angle, viewing distance ratio (`d / W_screen`), and screen-fill percentage.
- **Realistic Cinema Architecture**: Fluted acoustic side walls with warm sconce washes, ceiling pin-spot lights, pleated velvet curtains, speaker stacks, projector beam, live movie artwork projected onto the screen, and an in-theater **▶ Trailer** modal.

### 3. BookMyShow-Style Seat Selection & Selected-Seat POV
- **How Many Seats? (1–10)**: Select your ticket count (`1`–`10`) before entering the seat map (with zero automatic seat pre-selection).
- **Click-Your-Place Block Selection**: Clicking an available seat on the map selects the contiguous block of `N` seats starting at your chosen spot and immediately flies the 3D POV camera there.
- **Selected-Seats-Only POV Switching**: Click any of your selected seat badges (`👁 C14`, `C15`, ...) in the 3D HUD or side panel to switch the 3D camera among your chosen seats.

### 4. Customer Accounts & Booking Persistence (MySQL)
- **Sign In / Create Account**: Customer registration and authentication using `bcrypt` password hashing stored in MySQL (`pov_cinema.customers`).
- **Profile & Saved Bookings**: Update customer profile details and view past booking passes saved in `pov_cinema.bookings`.
- **QR E-Ticket Pass**: Generates a downloadable PNG QR reservation pass alongside a direct **Pay Official on BookMyShow ↗** checkout link.

---

## Project Structure

```text
d:\theattre\
├── app.py                   # Main Streamlit web application (Auth, Movies, Showtimes, 3D POV, E-Ticket)
├── components/
│   ├── __init__.py
│   ├── arena_3d.py          # Bidirectional Streamlit v2 Three.js 3D Stadium & Event Venue POV + SVG Aerial Map
│   └── theater_3d.py        # Bidirectional Streamlit v2 Three.js 3D Cinema + 2D Seat Map component
├── db/
│   ├── __init__.py
│   └── mysql_client.py      # MySQL persistence & bcrypt auth (customers, bookings tables)
├── scraper/
│   ├── __init__.py
│   ├── bms_client.py        # Live BookMyShow movie scraper & AES-256-CBC seat layout decryptor
│   └── bms_events.py        # Live BookMyShow Sports/Stadium, Concerts & Plays scraper + aerial polygon mapper
├── utils/
│   ├── __init__.py
│   └── pov_math.py          # 3D auditorium geometry & optical POV score engine
├── tests/
│   └── test_pov.py          # Unit & live integration tests
├── .env.example             # Environment variable template for MySQL
└── requirements.txt         # Python dependencies
```

---

## Setup & Installation

### Prerequisites
- Python **3.11+**
- Local **MySQL 8.0+** server running on port `3306`
- Internet access (for live BookMyShow data and Three.js WebGL module loading)

### 1. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Configure MySQL Environment
Copy `.env.example` to `.env` and set your MySQL credentials:
```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=pov_cinema
```
The database (`pov_cinema`) and tables (`customers`, `bookings`) are created automatically on first connection via `init_db()`.

### 3. Run the Application
```powershell
streamlit run app.py --server.port 8501
```
Open **http://localhost:8501** in your browser.

---

## Running Tests

```powershell
python -m pytest tests/test_pov.py -v
```

Includes:
- Seat string parsing, aisle/tier alignment, and 3D POV coordinate math tests.
- Live end-to-end BookMyShow regions, movies, showtimes, and decrypted seat layout checks.
- `bcrypt` password hashing/validation and MySQL query flow tests.

---

## Disclaimer
Real-time movie listings, showtimes, pricing, and seat availability are fetched from BookMyShow for preview and seat-perspective visualization. Official ticket payment and issuance take place directly on BookMyShow via the provided **Pay Official on BookMyShow ↗** link.
=======
# Python_Project
>>>>>>> 3a7f476f0ff98bbf51a0aac96601a26f4d81f9cc

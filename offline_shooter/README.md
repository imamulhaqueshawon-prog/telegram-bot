# 🔫 Free Fire Offline - Battle Royale (অফলাইন ব্যাটেল রয়্যাল)

An offline 2D top-down multiplayer shooter game heavily inspired by Free Fire. Players can connect with each other over a local Mobile Hotspot without needing an active internet connection!

মোবাইল হটস্পট ব্যবহার করে কোনো ইন্টারনেট কানেকশন ছাড়াই বন্ধুদের সাথে অফলাইনে একসাথে খেলার জন্য ফ্রি ফায়ারের মতো একটি ২ডি (2D) ব্যাটেল রয়্যাল গেম।

---

## 🎮 Features (ফিচারসমূহ)
1. **Multiplayer Local Play (মাল্টিপ্লেয়ার লোকাল গেমপ্লে):** Connect multiple clients to a single local hotspot server. (মোবাইল হটস্পট ব্যবহার করে একই নেটওয়ার্কে একাধিক প্লেয়ার একসাথে যুক্ত হতে পারবেন)।
2. **Shrinking Safe Zone (প্লেজোন বা সেফ জোন সঙ্কোচন):** A shrinking red safe zone circle just like Free Fire. Players taking damage outside the playzone! (ফ্রি ফায়ারের মতো একটি ক্ষয়িষ্ণু লাল সেফ জোন বা প্লেজোন, জোনের বাইরে থাকলে এইচপি কমতে থাকবে)।
3. **Obstacles & Cover (বাধা ও কভার):**
   - **Solid Rocks (পাথর):** Solid rocks that block player movement and shield you from incoming bullets. (শক্ত পাথরের তৈরি কভার যা প্লেয়ারদের বুলেট ও মুভমেন্ট ব্লক করে)।
   - **Foliage Bushes (ঝোপঝাড়):** Hide inside bushes to become completely invisible to other players! (ঝোপের ভেতরে লুকাতে পারলে অন্য কোনো শত্রু আপনাকে দেখতে পাবে না!)।
4. **Dynamic HUD (ডায়নামিক ইউজার ইন্টারফেস):** Keeps track of health (HP), current kills, alive players count, and beautiful Victory ("BOOYAH!") or Elimination screen. (এইচপি, মোট কিল, কতজন প্লেয়ার এলাইভ আছেন তার কাউন্ট এবং চমৎকার বুইয়া ("BOOYAH!") অথবা এলিমিনেটেড স্ক্রিন)।
5. **Fast-Paced Gameplay (দ্রুতগতির গেমপ্লে):** Smooth controls, direction angle synced to mouse/pointer, and real-time bullet physics. (স্মুথ কন্ট্রোল, মাউসের দিকে তাক করা গান-ব্যারেল এবং চমৎকার ফায়ার-মেকানিজম)।

---

## 🛠️ Requirements (প্রয়োজনীয় প্যাকেজ)
Make sure you have Python 3 and Pygame installed on your computer.
(আপনার কম্পিউটারে পাইথন এবং পাইগেম ইনস্টল করা থাকতে হবে)।

Install requirements using (প্যাকেজ ইনস্টল করার নিয়ম):
```bash
pip install -r requirements.txt
```

---

## 🗺️ How to Play Over Local Hotspot (মোবাইল হটস্পট দিয়ে যেভাবে খেলবেন)

### Step 1: Network Setup (নেটওয়ার্ক সেটআপ)
1. **Host Device (হটস্পট হোস্ট ডিভাইস):** One player needs to turn on their mobile phone's **Portable Hotspot** (হটস্পট চালু করতে হবে) OR have everyone connected to the exact same Wi-Fi router. (অথবা সবাই একই ওয়াই-ফাই রাউটারের সাথে কানেক্ট থাকতে হবে)।
   - Note: Internet data is NOT required. Only local connection matters. (কোনো ইন্টারনেট বা ডেটার প্রয়োজন নেই, শুধু লোকাল কানেকশন থাকলেই হবে)।
2. **Other Devices (অন্যান্য ডিভাইসসমূহ):** All other players must connect their PC/laptops to that mobile hotspot or Wi-Fi network. (অন্যান্য সকল প্লেয়ারদের কম্পিউটার/ল্যাপটপ সেই মোবাইল হটস্পট বা ওয়াই-ফাই নেটওয়ার্কের সাথে যুক্ত করতে হবে)।

### Step 2: Run the Server (সার্ভার হোস্ট করার নিয়ম)
On the computer hosting the server (যে কম্পিউটারে সার্ভার চালানো হবে):
1. Find your local IP address:
   - **Windows:** Open Command Prompt (`cmd`) and type `ipconfig`. Look for the "IPv4 Address" under your connected Wi-Fi adapter (e.g., `192.168.137.1` or `192.168.1.10`).
   - **Linux/Mac:** Open Terminal and type `hostname -I` or `ifconfig`.
2. Start the game server using (সার্ভার স্ক্রিপ্টটি চালু করুন):
   ```bash
   python offline_shooter/server.py
   ```
3. Share the local IP address with your friends! (স্থানীয় আইপি অ্যাড্রেসটি আপনার বন্ধুদের সাথে শেয়ার করুন)।

### Step 3: Join and Play (গেম খেলে শুরু করার নিয়ম)
On all players' computers (including the server host if they wish to play):
1. Start the game client (গেম ক্লায়েন্ট স্ক্রিপ্টটি চালু করুন):
   ```bash
   python offline_shooter/client.py
   ```
2. In the lobby screen, input:
   - **Your Name:** (আপনার নাম দিন)
   - **Server IP:** Enter the Host's local IP address (e.g., `192.168.137.1` or `127.0.0.1` if playing on the same machine). (হোস্ট ডিভাইসের লোকাল আইপি অ্যাড্রেস দিন)
   - **Server Port:** `5555`
3. Click **CONNECT / JOIN** to land on the battlefield! (কানেক্ট বাটনে ক্লিক করে যুদ্ধক্ষেত্রে ল্যান্ড করুন!)।

---

## 🕹️ Game Controls (নিয়ন্ত্রণসমূহ)
- **W, A, S, D / Arrow Keys:** Move player character (মুভমেন্ট/চলাফেরা করা)।
- **Mouse Movement:** Aim and change direction (লুক এবং গান তাক করা)।
- **Left Mouse Click:** Shoot bullets (ফায়ার/গুলি করা)।
- **Playzone:** Stay inside the shrinking orange-red safe zone circle to prevent HP loss! (টিকে থাকতে জোনের বাইরে যাওয়া যাবে না!)।
- **Rocks (Cover):** Go behind rocks to block enemies' bullets. (বুলেট থেকে বাঁচতে পাথরের কভার নিন)।
- **Bushes (Camouflage):** Walk into bushes to hide from your enemies. (শত্রুর চোখ ফাঁকি দিতে ঝোপের আড়ালে লুকান)।

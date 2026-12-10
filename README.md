# ✨ SHOFI CODEX — TikTok Video & User Info API

> **বটেই সরাসরি ভিডিও দেখার ও `/info` কমান্ডে প্রোফাইল তথ্য ও ছবি পাওয়ার জন্য তৈরি একটি আধুনিক Flask API।**

এই API দিয়ে যেকোনো পাবলিক TikTok লিঙ্ক থেকে **ওয়াটারমার্কহীন ভিডিওর লিঙ্ক ও মেটাডেটা** এবং যেকোনো TikTok ইউজারনেম থেকে **প্রোফাইল পিকচার (`profile_pic` / `photo_url`) ও ইউজার ইনফো** পরিষ্কার JSON আকারে পাওয়া যায়। এটি টেলিগ্রাম বটের সাথে যুক্ত করলে ইউজারকে আলাদা লিঙ্কে না ঢুকিয়ে চ্যাটের ভেতরেই ভিডিও প্লে ও প্রোফাইল তথ্য দেখানো যায়।

---

## 🌟 কী কী সুবিধা রয়েছে?

* 🎥 **No-Watermark Video (`/tiktok` বা `/tt`):** `tiktok.com`, `vm.tiktok.com`, `vt.tiktok.com`, `m.tiktok.com` লিঙ্ক থেকে ওয়াটারমার্ক ছাড়া ভিডিও লিঙ্ক, HD ভিডিও লিঙ্ক, অডিও/মিউজিক লিঙ্ক, টাইটেল এবং রেডি ক্যাপশন দেয়।
* 👤 **User Info & Profile Pic (`/info` বা `/user` বা `/profile`):** যেকোনো ইউজারনেম (`@username` বা `username`) দিলে ডিসপ্লে নাম, বায়ো, ফলোয়ার, ফলোয়িং, লাইক, ভিডিও সংখ্যা, প্রোফাইল ছবি এবং রেডি ক্যাপশন ফেরত দেয়।
* 🔄 **Multi-Source Fallback:** একাধিক upstream সোর্স ও HTML মেটা/JSON পার্সিং ব্যবহার করে রেসপন্স নিশ্চিত করে।
* ⚡ **Fast Memory Cache (`300s`):** একই লিঙ্ক বা ইউজারনেম বারবার কল করলে ৫ মিনিটের ক্যাশ থেকে দ্রুত রেসপন্স দেয়।
* ☁️ **Vercel Ready:** `app.py`, `requirements.txt` এবং `vercel.json` দিয়ে সহজেই Vercel-এ ডিপ্লয় করা যায়।

---

## 📂 ফাইলের তালিকা

| ফাইল | কাজ |
| :--- | :--- |
| `app.py` | মূল Flask API সোর্স (ভিডিও লিঙ্ক + `/info` ইউজার ইনফো ও প্রোফাইল পিক) |
| `requirements.txt` | প্রয়োজনীয় Python লাইব্রেরি (`flask`, `requests`) |
| `vercel.json` | Vercel Serverless Python রাউটিং সেটিংস |
| `README.md` | প্রজেক্ট পরিচিতি ও ব্যবহারের গাইড |

---

## 🛠️ Vercel-এ ডিপ্লয় করার ধাপ

1. GitHub-এ একটি নতুন রিপোজিটরি খুলে **`app.py`**, **`requirements.txt`**, **`vercel.json`** ও **`README.md`** আপলোড করো।
2. **Vercel** ড্যাশবোর্ডে গিয়ে **Add New → Project** থেকে রিপোজিটরিটি ইম্পোর্ট করো।
3. প্রয়োজনে **Environment Variables** যোগ করো:
   * `CREATE_CREDIT` = `@SHOFI_CODEX`
   * `UPSTREAM_API_URL` = তোমার কাস্টম ভিডিও upstream API লিঙ্ক (ঐচ্ছিক)
   * `USER_UPSTREAM_API_URL` = তোমার কাস্টম ইউজার upstream API লিঙ্ক (ঐচ্ছিক)
4. **Deploy** বাটনে চাপ দাও—ডিপ্লয় হয়ে গেলে তোমার লাইভ API URL পেয়ে যাবে (যেমন `https://your-api.vercel.app`)।

---

## 🔗 API Endpoints ও উদাহরণ

### ১. API স্ট্যাটাস চেক
```http
GET [https://your-api.vercel.app/](https://your-api.vercel.app/)
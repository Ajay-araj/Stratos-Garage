# Deploying Stratos Garage

| Part | Where | Cost |
|---|---|---|
| Database (PostgreSQL) | Neon | Free plan |
| Backend (Django, Docker) | Render | Free plan |
| Product images | Cloudinary | Free plan |
| Emails (OTP, orders, password reset) | Brevo | Free plan, 300 emails a day |
| Online payments | Razorpay | Test mode is free |
| Website (React) | Vercel | Free plan |

You do **not** need Redis or Celery. Plans and dashboard menus change, so labels may differ slightly.

**Never put keys in the code or in GitHub.** They go only into the Render and Vercel settings pages,
or into `backend/.env` on your own computer (Git ignores that file).

## Step 1: Collect the keys

### Required

**1. `DATABASE_URL` (Neon)**
1. Sign up at https://neon.tech and create a project. Pick the region closest to your Render region.
2. Press **Connect** and copy the connection string: `postgresql://user:password@...neon.tech/neondb?sslmode=require`

**2. `CLOUDINARY_URL` (Cloudinary)**
1. Sign up at https://cloudinary.com and open **Settings > API Keys**.
2. Copy the "API environment variable": `cloudinary://<api key>:<api secret>@<cloud name>`.
   Leave out the `CLOUDINARY_URL=` in front if it is copied too.

Without this, uploaded pictures disappear whenever Render restarts.

**3. `BREVO_API_KEY` and `DEFAULT_FROM_EMAIL` (Brevo)**
1. Sign up at https://www.brevo.com.
2. Under **Senders**, add and verify the email address your shop sends from.
3. Open **SMTP & API > API Keys** and create a key. It must be an **API key**, not an SMTP key.
4. Set `DEFAULT_FROM_EMAIL` to the verified address: `Stratos Garage <you@example.com>`

Without this nobody can sign up, because the sign-up code is sent by email.
Gmail SMTP does not work on Render's free plan: Render blocks the SMTP ports there.

**4. `SECRET_KEY` (Django)**
No website needed. Render creates it automatically when you use `render.yaml`. To make one yourself:

```
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

**5. `ADMIN_EMAIL` and `ADMIN_PASSWORD`**
You choose these. They create your admin account on the first start. Use a strong password.

### Optional: online payments

**6. `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`**
1. Sign up at https://dashboard.razorpay.com and stay in **Test Mode**.
2. Open **Account & Settings > API Keys** and generate a key. The secret is shown only once.

Live keys (`rzp_live_...`) need Razorpay's business verification (KYC).

**7. `RAZORPAY_WEBHOOK_SECRET`** (after the backend is online)
1. In Razorpay open **Account & Settings > Webhooks** and add `https://<your-backend>.onrender.com/api/payments/webhook/razorpay/`
2. Make up a long random secret, enter it there, and put the same value in Render.
3. Select the events `payment.captured` and `payment.failed`.

Until you add Razorpay keys the shop offers Cash on Delivery only. For a college demo you can set
`DEMO_PAYMENTS=True` to show a clearly marked pretend payment. Do not do that in a real shop.

## Step 2: Backend on Render

1. Push the code to GitHub.
2. At https://dashboard.render.com choose **New > Blueprint** and select the repository. Render reads `render.yaml`.
3. Fill in the values it asks for. For `FRONTEND_URL` use `http://localhost:3000` for now.
4. Wait for the deploy, then open `https://<your-backend>.onrender.com/api/health/`. It should say `"status":"ok"`.

Each start creates the tables and categories automatically. `SEED_DEMO_PRODUCTS=True` adds eight example products.

## Step 3: Website on Vercel

1. At https://vercel.com choose **Add New > Project** and import the repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `VITE_API_URL` = `https://<your-backend>.onrender.com`
4. Deploy and copy the website address.

If you change `VITE_API_URL` later you must redeploy, because it is built into the website.

## Step 4: Connect the two

In Render, set `FRONTEND_URL` to your Vercel address, for example `https://stratos-garage.vercel.app`, and save.
It is used to allow the website to call the backend and to build password reset links.

## Step 5: Check it

1. Sign up with a real email address and enter the code.
2. Add a product to the cart and place a Cash on Delivery order.
3. Sign in at `https://<your-backend>.onrender.com/admin/` with your admin account.

## If something goes wrong

| What you see | Reason |
|---|---|
| First page load takes about a minute | Render's free plan sleeps when unused. Normal. |
| Render log: `SECRET_KEY is missing or too weak` | Set `SECRET_KEY` (step 1.4). |
| "Cannot reach the server", or a CORS error in the browser | `FRONTEND_URL` in Render does not match the website address, or `VITE_API_URL` is wrong. |
| No sign-up email | Check the Render log for `[email]`. Usually the sender is not verified in Brevo. Check spam too. |
| Pictures vanish after a while | `CLOUDINARY_URL` is not set. |
| Admin page has no styling, or `DisallowedHost` | You use a custom domain: add it to `ALLOWED_HOSTS`. |

## Running it on your own computer

You need Python 3.12 or newer, Node.js 22 and PostgreSQL with an empty database named `stratogarage_db`.

```
cd backend
pip install -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py bootstrap_site --demo
python manage.py runserver
```

In a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Without a Brevo key, emails (including the sign-up code) are printed in the backend terminal.

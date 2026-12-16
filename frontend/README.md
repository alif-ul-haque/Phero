# Phero (ফেরো) app: setup and user guide

[![Live demo: phero-rho.vercel.app](https://img.shields.io/badge/Live%20demo-phero--rho.vercel.app-0f7b5f?style=for-the-badge&logo=vercel)](https://phero-rho.vercel.app/)

> ### 🌐 Live demo: **[phero-rho.vercel.app](https://phero-rho.vercel.app/)**
> Everything in this guide works on the live site, in any browser, with nothing to install. Running it locally ([section 1](#1-run-it-locally)) is optional.

This folder holds the Phero web app for Round 1 of Aethermind 2026. It is a **React 19 + TypeScript** app built with **Vite**, styled with **Tailwind CSS** and **shadcn/ui-style** components, with **React Router**, **i18next** (English and Bangla), **Recharts** and **react-leaflet**.

There is no backend yet. Under the rulebook (§5.3), backend, database and AI/ML code may only be written from 11 Dec 2026, 12:00 PM. Until then, accounts, drop-offs and the ledger are kept in the browser's local storage, so all roles share the same records on one device. One-time codes and SMS are shown on screen, and no real money moves. Every shop, person and company in the pilot data is fictional.

**Contents**

1. [Run it locally](#1-run-it-locally)
2. [Test accounts and pilot data](#2-test-accounts-and-pilot-data)
3. [Screen map](#3-screen-map)
4. [The welcome page](#4-the-welcome-page)
5. [Sign up (register a shop)](#5-sign-up-register-a-shop)
6. [Log in](#6-log-in)
7. [Shopkeeper app](#7-shopkeeper-app)
8. [Brand / PRO console](#8-brand--pro-console)
9. [Admin console](#9-admin-console)
10. [Read-only audit link](#10-read-only-audit-link)
11. [A full walkthrough across all roles](#11-a-full-walkthrough-across-all-roles)
12. [Rules the app applies](#12-rules-the-app-applies)
13. [Troubleshooting](#13-troubleshooting)
14. [Folder layout](#14-folder-layout)

---

## 1. Run it locally

### Prerequisites

- **Git**
- **Node.js 20.19 or newer**, with npm. Check with `node -v`. Download it from [nodejs.org](https://nodejs.org) if needed.
- A modern browser: Chrome, Edge or Firefox.

### Install

```bash
git clone https://github.com/alif-ul-haque/Phero.git
cd Phero
npm install
```

`npm install` in the repository root installs the app in `frontend/` for you. You can also run `cd frontend` and then `npm install` there. Both work.

### Start

All commands work from the repository root or from inside `frontend/`.

| What | Command | Then open |
|---|---|---|
| Development server, reloads on every save | `npm run dev` | http://localhost:5173 |
| Production build (type-checks first) | `npm run build` | output in `frontend/dist/` |
| Serve the production build | `npm run preview` (after `npm run build`) | http://localhost:4173 |
| Type-check only | `npm run typecheck` | |

Stop the server with **Ctrl + C** in the terminal.

### Data mode: local or API

Every screen reads and writes data through one interface, `PheroApi` (`src/api/port.ts`). `VITE_DATA_MODE` picks which adapter is behind it when the app starts:

| `VITE_DATA_MODE` | Adapter | Data |
|---|---|---|
| `local` (default) | `LocalApi` (`src/api/local/`) | The Round-1 pilot data in this browser's localStorage. No server and no internet needed. This is the Demo Day fallback. |
| `api` | `HttpApi` (`src/api/http/`, arrives with task FE-02) | The FastAPI backend at `VITE_API_URL` |

To change it, copy `.env.example` to `.env.local` in `frontend/`, edit the values and restart `npm run dev`.

### Open it on your phone (same Wi-Fi)

The shop app is designed for a phone. To try the camera:

```bash
cd frontend
npx vite --host
```

Vite prints a **Network** address such as `http://192.168.0.12:5173`. Open it on a phone on the same Wi-Fi. **Take photo** then opens the phone camera. Photos stay on the phone.

### Offline

Fonts and all libraries are bundled, so after `npm install` the app works without internet. Only the map tiles on the brand dashboard need a connection.

---

## 2. Test accounts and pilot data

These accounts are also listed under **Pilot test accounts** on the login page, below the form. Click an account: the app opens its tab and fills in the phone number, or the email and password. Then click **Send code** (shopkeeper) or **Log in** (brand, admin).

| Role | How to log in | Lands on |
|---|---|---|
| Shopkeeper: Jamal Store | Phone `01711-000014`, then the 6-digit code from the on-screen SMS | `/shop` |
| Brand / PRO: Shonali Consumer Products Ltd. | Email `brand@shonali.example`, password `shonali2026` | `/brand` |
| Admin: Phero operations | Email `admin@phero.example`, password `phero-admin` | `/admin` |

The pilot data also includes:

| What | Details |
|---|---|
| Other approved shops | Bismillah Store `01711-000012`, Ma Babar Doa Store `01711-000013`, Shapla Store `01711-000015`, Rahman General Store `01711-000016`, New Bhai Bhai Store `01711-000017`, Nabil Mudi Dokan `01711-000018`, Ruposhi Store `01711-000019`, Al-Amin Store `01711-000020`, Kona Store `01711-000021` |
| Shops waiting for approval | Moyna Store `01811-220022`, Taj General Store `01911-330023` |
| Collectors at Jamal Store | Rokeya `01712-344521`, Shefali `01819-552310`, Amena `01923-118876` (prefers shop discount) |
| Other collectors | Karim `01556-704412` (Shapla Store), Hasan `01633-908871` (Bismillah Store) |
| Ledger | Four drop-offs from today, D-1040 to D-1043: two paid, one held for review (D-1041) and one rejected as a duplicate photo |

To start again from this data, log in as admin and click **Reset pilot data on this device** at the bottom of the Overview page.

---

## 3. Screen map

```
                           Welcome  /
            ┌────────────────┼──────────────────────┐
         Sign up          Log in               (audit link from a brand)
         /signup          /login                  /verify/:token
            │       ┌────────┼────────────┐        read-only ledger
            │   Shopkeeper  Brand / PRO   Admin
            │   phone+OTP   email+pw      email+pw
            ▼       ▼          ▼             ▼
  "Application   /shop       /brand        /admin
   received"     ├ Home      ├ Dashboard   ├ Overview
   (until admin  ├ New       ├ EPR report  ├ Shops
    approves)    │  drop-off ├ Audit links ├ Review queue
                 ├ Collectors              ├ Pickups
                 │  └ Passport             ├ Brand accounts
                 └ Earnings                └ Ledger
```

- Each role can only open its own area. If you open another role's address, for example `/admin` while logged in as a shopkeeper, the app sends you back to your own home page. If you are not logged in, it sends you to the login page.
- The **Phero logo** (top left) takes you to your area's home page. In the brand and admin consoles it opens the first page in the menu.
- **Log out** is in the top-right corner. In the shop app it is the door-with-arrow icon on a phone, and at the bottom of the left sidebar on a computer. Logging out returns you to the welcome page.
- If you open the welcome page while logged in, the header shows **My dashboard** instead of **Log in / Sign up**.
- The **বাংলা / English** button switches the language of the welcome page, login, sign-up and the whole shop app. The choice is remembered. The brand and admin consoles are in English.

---

## 4. The welcome page

Address: `/`

| Part | What it does |
|---|---|
| Header | **বাংলা** switches the language. **Log in** opens `/login`. **Sign up** opens `/signup`. |
| Top section | Explains what Phero does. **Register your shop** opens sign-up. **Log in** opens login. |
| Figures | The 15% EPR target, Dhaka's 37.2% recycling rate, a picker's daily income today |
| How it works | The five steps: drop-off, verify, pay, move, prove |
| Who uses Phero | One card per user type, with how they log in and what they can do. **Register your shop** and **Log in** on the Shopkeeper card; **Brand login** on the Brand / PRO card; **Admin login** on the Admin card. These open the login page with the right tab already selected. The Collector card has no button, because collectors do not log in. |
| Bottom band | **Register your shop** |

---

## 5. Sign up (register a shop)

Only **shopkeepers** sign up. Brand and PRO accounts are created by the admin, and collectors are registered by the shopkeeper.

**Step by step**

1. On the welcome page, click **Sign up** (top right) or **Register your shop**. You arrive at `/signup`.
2. Fill in the form:
   - **Shop name**
   - **Owner's name**
   - **Mobile number (used to log in)**: 11 digits, e.g. `01755-123456`. It must not be registered already.
   - **Thana**: Mohammadpur, Dhanmondi, Mirpur or Tejgaon
   - **Address or landmark**
   - **Use my current location** (optional): the browser asks for permission. If you refuse, the centre of the thana is used. Every drop-off is checked against this location.
   - Tick **I have room for a 50 L collection bin**.
   - Tick **I agree to the shop terms…**
3. Click **Send verification code**.
   - If a field is missing or a box is unticked: *Fill in every field and tick both boxes.*
   - If the number is already registered: *This number is already registered. Log in instead.*
4. An SMS notification slides in at the top of the screen: *Phero: your login code is 123456…* (the code changes each time). **Tap the notification** to fill in the code, or type it into the box.
5. Click **Verify and send application**.
6. You are now logged in as that shop. The home page shows **Application received** with three steps (application sent → admin review and visit → bin and mat delivered) and the details you entered. The other tabs (**New drop-off**, **Collectors**, **Earnings**) bring you back to this page until the shop is approved.
7. An admin approves the shop: see [Admin → Shops](#shops). After that, the shop's home page shows the full shop app. Log out and back in, or simply reload, if it is still open.

If the admin rejects the application, the home page says so, and logging in with that number shows *This shop's application was not approved.*

---

## 6. Log in

Address: `/login`. Open it with **Log in** in the header, or with a button on a welcome-page card.

The page has three tabs: **Shopkeeper**, **Brand / PRO** and **Admin**. Below the form is the **Pilot test accounts** list, which is always shown, and a note for collectors (they do not need an account).

**Quickest way in:** click a pilot account. Its tab opens, its details are filled in and the row shows *Filled in*. Then click **Send code** or **Log in**.

**Phone numbers:** every phone field in the app puts in the hyphen for you. Type the 11 digits (`01711000014`); after the 5th digit the field shows `01711-`. Bangla digits and a pasted `+880` prefix also work.

### Shopkeeper: phone number and one-time code

1. Select the **Shopkeeper** tab (it is selected by default).
2. Type the **Shop's mobile number**, e.g. `01711-000014`, and click **Send code**.
   - *No shop is registered with this number.* means the number is unknown. Use **Register your shop** below the form.
3. An SMS notification appears at the top. **Tap it** to fill in the 6-digit code, or type the code.
4. Click **Verify and log in**. You land on the shop **Home** page (`/shop`).
   - *Wrong code.* means the code does not match the latest SMS.
   - **Use a different number** goes back to step 2.

### Brand / PRO and Admin: email and password

1. Select the **Brand / PRO** or **Admin** tab.
2. Type the **Email** and **Password** (see [test accounts](#2-test-accounts-and-pilot-data)) and click **Log in**.
   - *Email or password is wrong.* means no account matches.
3. A brand lands on the **Dashboard** (`/brand`); an admin lands on the **Overview** (`/admin`).

If the app sent you to the login page because you opened a protected page, you return to that page after logging in.

---

## 7. Shopkeeper app

Address: `/shop`. The shop app works in Bangla or English, and its layout follows the screen size:

- **Top bar** (phone): the shop name, the **বাংলা / English** button and the log-out icon.
- **Bottom tab bar** (phone): **Home**, **New drop-off**, **Collectors**, **Earnings**.

These two bars are the phone layout. On a computer (a window 1024 px wide or more), they become a **left sidebar** with the shop name, the same four menu items, the **বাংলা / English** button and **Log out**, and each page uses two columns. For example, the New drop-off form shows the collector and weight on the left and both photos side by side on the right.

### Home (`/shop`)

- A greeting and the shop name
- **New drop-off**: the big green card opens the drop-off form.
- **Today**: number of drop-offs, kg collected and your commission
- A yellow notice if any of today's drop-offs are waiting for admin review
- **Collection bin**: how full the shop's 50 L bin is, and whether a pickup van is booked
- **Today's drop-offs**: tap any row to open that drop-off.

### New drop-off (`/shop/new`)

1. **Collector's phone number**: click the field to see the list of **Registered collectors** at your shop (name and number). Click a collector to fill in their number; you can also use the arrow keys and Enter. Typing digits narrows the list. For a collector who is not in the list, type their full 11-digit number.
   - A registered collector shows *Found: Rokeya · bKash ready*. Their preferred reward is selected for you.
   - An unknown number opens a yellow box, **New collector: register them with this drop-off**. Enter the **Collector's name** and, if it differs from the phone number, the **bKash number for payouts**. The collector is registered when you submit.
2. **Photo of the items on the Phero mat**: either **Take photo** (opens the camera on a phone, or a file picker on a computer), or tap the small **1** or **2** button next to *Sample photo* to use a built-in photo. **Retake** replaces the photo.
3. **Photo of the scale display**: **Take photo**, or the **1** button next to *Sample photo*. The sample scale reads 2.79 kg and fills the weight with **2.80** if it is empty.
4. **Weight shown on the scale**: the kg you read on the scale.
5. Check the location line, which shows how far you are from the shop.
6. **Pay the collector by**: **bKash** or **Shop discount**.
7. Click **Check and pay**. If something is missing: *Add both photos and the weight first.*

The next screen shows the seven agent steps (photo quality, detection, brands, weight split, fraud check, payout and SMS, ledger). The app then opens the drop-off page with one of three results:

| Result | When | What you see | Buttons |
|---|---|---|---|
| **Paid** | The photo is new, the typed weight is within ±5% of the scale photo, and the collector is under 15 kg today | Amount sent; detected items and plastic types; brand share and kg per brand; weight check; integrity checks; payout and your commission; the Bangla SMS sent to the collector; the ledger entry and hashes | **New drop-off**, **Open (name)'s Passport**, **Back to home** |
| **Blocked: this photo was used before** | The mat photo matches an earlier drop-off | This photo next to the earlier one, and why it was blocked. No money is sent. | **Take a new photo** |
| **Held for review** | The typed weight is more than 5% away from the scale photo, or the collector goes over 15 kg today | Both photos and the reasons. No money moves until an admin decides. | **Back to home** |

Example: register a new collector, tap sample **2** for the mat and sample **1** for the scale, then change the weight to **25**. The drop-off is held for review.

Once an admin approves a held drop-off, its page shows it as paid, *Approved after admin review*. If the admin rejects it, the page shows *Rejected after review*.

### Collectors (`/shop/collectors`)

- **Register collector** opens the registration form.
- **Search name or phone** filters the list.
- Each row shows the name, masked phone, drop-offs and kg at your shop, and the preferred reward. **Tap a row** to open the collector's **Picker Passport**.

**Register a collector** (`/shop/collectors/new`)

1. Enter the **Collector's phone number** and **Collector's name**.
2. Leave **bKash is on this number** ticked, or untick it and enter a different bKash number.
3. Choose the **Preferred reward**: bKash or Shop discount.
4. Tick **The collector agrees to receive payouts and SMS on this number.**
5. Click **Register**. Next, either **Record a drop-off for (name)**, which opens the drop-off form with the phone filled in, or go back to **Collectors**.

**Picker Passport** (`/shop/collectors/<phone>`)

The collector's 30-day record: earnings, kg, active days, an income chart, recent drop-offs and the shops they use. **Share with an NGO (with their consent)** creates a read-only share link.

### Earnings (`/shop/earnings`)

- Your commission this month and the kg behind it (Tk 3 per kg, paid on the 1st)
- **Today**: each paid drop-off and its commission. Tap one to open it.
- **Past payouts**: earlier months

---

## 8. Brand / PRO console

Address: `/brand`. The menu at the top has **Dashboard**, **EPR report** and **Audit links**. The company name and **Log out** are on the right.

### Dashboard (`/brand`)

- Buttons: **Export CSV** downloads the progress figures. **Share audit link** opens Audit links. **Open EPR report** opens the report.
- Collected this EPR year, flexible packaging against the 15% target, verified drop-offs, partner shops
- **Collection vs target**: one bar per EPR category (flexible, rigid, single-use). The dashed line marks how much of the year has passed.
- **Collected per month**: a stacked chart
- **Partner shops** map: circle size shows kg this month; colour shows how full the bin is. Click a circle for details. The map needs internet.
- Tables: by thana, end of life, collected by SKU
- **Ask the EPR agent**: an example question with a cited answer

A brand account created by the admin, other than the pilot brand, sees its onboarding steps instead, because its SKUs are not on the weighing table yet.

### EPR report (`/brand/report`)

The report a brand or PRO files: summary, collection against target, where the material went, collected by SKU, evidence and audit trail, and sources. **Save as PDF** opens the browser's print dialog; choose *Save as PDF*. **Dashboard** goes back.

### Audit links (`/brand/share`)

1. Click **Create link**. A new link appears: `…/verify/<token>`.
2. **Copy** copies it, so you can send it to an auditor, your PRO or the Department of Environment.
3. **Open** opens the read-only view in a new tab: see [section 10](#10-read-only-audit-link).
4. **Revoke** turns a link off. After that it shows *This link is not valid*.

---

## 9. Admin console

Address: `/admin`. The menu at the top has **Overview**, **Shops**, **Review queue**, **Pickups**, **Brand accounts** and **Ledger**.

### Overview (`/admin`)

- Four tiles, each linking to its page: **Shops waiting for approval**, **Held drop-offs to review**, **Bins due for pickup**, **Brand / PRO accounts**. A yellow dot means something is waiting.
- **Needs a decision**: new shops and held drop-offs. Click one to open it.
- **Latest ledger entries**, with **Open ledger**
- **Reset pilot data on this device** (bottom right) restores the starting data after a confirmation.

### Shops

Address: `/admin/shops`.

- **Waiting for approval**: one card per application with owner, phone, address and location. Click **Approve** and the shop can take drop-offs straight away. Click **Reject** and the shop cannot log in.
- **All shops**: every approved or rejected shop with its bin fill and paid kg.

### Review queue (`/admin/review`)

1. Pick a drop-off in the **Held** list on the left.
2. On the right are its photos, GPS, typed weight, checks, ledger entry and chain of custody. A yellow box shows the typed weight, the scale-photo reading and what approving would pay.
3. **Approve at scale reading** pays the collector for the weight read from the scale photo and credits the shop. **Reject** pays nothing; the collector is told by SMS.
4. Decided drop-offs move to **Decided by admin**. The shop sees the decision on that drop-off's page.

### Pickups (`/admin/pickups`)

- **Today's van route R-07**: the shops booked or due, in order, ending at the recyclers
- **Bins**: fill, approximate kg and status per shop (**OK**, **Due** above 85%, **Booked**)
  - **Book van** adds a shop to the route.
  - **Mark picked up** empties the bin and takes the shop off the route. The shop's home page shows the empty bin.

### Brand accounts (`/admin/brands`)

1. Fill in **Company or PRO**, **Contact person** and **Login email**.
2. Click **Create account**. A green box shows the email and a **temporary password**, shown once, with a copy button.
3. The brand can now log in on the **Brand / PRO** tab with that email and password.

### Ledger (`/admin/ledger`)

- **Ledger entries**: every drop-off, whether paid, held or rejected. Click a row to see its evidence on the right.
- **Verify the ledger**: **Verify hash chain** walks the chain and reports *Chain intact* or the first broken entry.

---

## 10. Read-only audit link

Address: `/verify/<token>`. It needs no login.

Anyone with a link from a brand sees **Collection evidence and ledger**: the batches, each batch's photos, GPS, checks, hashes and chain of custody, and the **Verify hash chain** button. They cannot change anything. A revoked or unknown link shows *This link is not valid*.

Until the backend exists, links work only in the browser where they were created.

---

## 11. A full walkthrough across all roles

This takes about ten minutes and touches every role.

1. **Welcome.** Open http://localhost:5173 and read the page. Click **বাংলা** to see it in Bangla, then **English** to switch back.
2. **Shopkeeper.** Click **Log in**. On the **Shopkeeper** tab, enter `01711-000014`, click **Send code**, tap the SMS and click **Verify and log in**.
3. **A paid drop-off.** Tap **New drop-off**. Enter `01712-344521` (*Found: Rokeya*). For the mat tap sample **1** (next to *Sample photo*); for the scale tap sample **1**. Click **Check and pay**. You get *Tk 34 sent to Rokeya*. Click **Open Rokeya's Passport** to see the collector's 30-day record.
4. **A blocked drop-off.** Tap **New drop-off** again, enter the same number, and tap sample **1** again for the mat and sample **1** for the scale. Click **Check and pay**: *Blocked: this photo was used before*.
5. **A new collector and a held drop-off.** Tap **New drop-off**, enter a new number such as `01799-000777`, and type a name in the yellow box. Tap sample **2** for the mat and sample **1** for the scale, then change the weight to `25`. Click **Check and pay**: *Held for review*.
6. Check **Home**, **Collectors** and **Earnings**, then log out (top-right icon).
7. **Register a shop.** Click **Sign up**, fill in the form, tick both boxes, **Send verification code**, tap the SMS and click **Verify and send application**. You see **Application received**. Log out.
8. **Admin.** **Log in** → **Admin** tab → `admin@phero.example` / `phero-admin`.
   - **Shops**: **Approve** your new shop.
   - **Review queue**: open the 25 kg drop-off and click **Approve at scale reading** (or **Reject**).
   - **Pickups**: **Book van** for a shop, then **Mark picked up**.
   - **Brand accounts**: create an account and note the temporary password.
   - **Ledger**: click **Verify hash chain**.
   - Log out.
9. **The new shop.** Log in with the number you registered in step 7. It now has the full shop app. Log out.
10. **Brand.** **Log in** → **Brand / PRO** tab → `brand@shonali.example` / `shonali2026`. Look at the dashboard and map, click **Open EPR report** and **Save as PDF**, then go to **Audit links**, click **Create link** and **Open**. The link works without a login. Back in Audit links, click **Revoke** and reload the link: it is no longer valid.
11. Optional: log in with the brand account you created in step 8. It shows the onboarding steps.

---

## 12. Rules the app applies

| Rule | Value |
|---|---|
| Collector payout | Tk 12 per kg |
| Shop commission | Tk 3 per kg, paid monthly |
| Daily cap per collector | 15 kg. Above it, the drop-off is held. |
| Weight check | The typed kg must be within ±5% of the scale-photo reading, or the drop-off is held. |
| Duplicate photo | A mat photo seen before is blocked. Photos are identified by their SHA-256 hash. |
| Admin approval of a held drop-off | Pays at the scale-photo reading, not the typed weight |
| Bin | About 2% fuller per paid kg. A pickup is due above 85%. |
| Ledger | Every drop-off is an entry whose hash covers the previous entry's hash. |
| Brand split of a batch | `kg_b = W × n_b·g_b / Σ n_k·g_k`: the batch weight split by each brand's item count × unit weight in the mat sample. Items that cannot be attributed are reported as unattributed. |

Until the detector is connected, detections and brand shares come from the pilot model's sample output. A photo you take yourself is noted as such on the drop-off page.

---

## 13. Troubleshooting

| Problem | Fix |
|---|---|
| `npm error enoent Could not read package.json` | You are in a folder without a `package.json`. Run the commands in the repository root (`Phero/`) or in `Phero/frontend/`. |
| `npm install` fails or Vite will not start | Check `node -v`: Node.js 20.19 or newer is needed. |
| Port 5173 is busy | Vite picks the next free port and prints it. Use the address it shows. |
| A page sends me back to `/login` | That page belongs to a role you are not logged in as. Log in with the right tab. |
| A page sends me to my own home page | You are logged in as a different role. **Log out** first. |
| A new shop's tabs keep returning to Home | The shop is not approved yet. Approve it as admin under **Shops**. |
| The SMS with the code disappeared | It hides after 30 seconds. Click **Use a different number** (or **Send verification code** again) to get a new code. |
| The map is grey | The map tiles need internet. Everything else works offline. |
| I want the starting data back | Admin → Overview → **Reset pilot data on this device**. Or clear this site's data in the browser (local storage keys `phero.store.v2`, `phero.session`, `phero.lang`). |
| Accounts I created are missing on another device or browser | Data is stored per browser until the backend exists. |

---

## 14. Folder layout

| Path | What it holds |
|---|---|
| `index.html`, `public/` | The HTML entry, favicon and web app manifest |
| `src/App.tsx` | All routes, with a guard per role |
| `src/pages/Welcome.tsx` | Welcome page |
| `src/pages/auth/` | Login and shop sign-up |
| `src/pages/shop/` | Shopkeeper app: home, new drop-off, processing, drop-off page, collectors, Passport, earnings |
| `src/pages/brand/` | Brand / PRO dashboard, EPR report, audit links |
| `src/pages/admin/` | Admin overview, shops, review queue, pickups, brand accounts, ledger |
| `src/pages/SharedAudit.tsx` | The public read-only audit view |
| `src/components/` | Layout shells, the ledger view, shadcn/ui-style UI components, SVG illustrations |
| `src/state/` | Sign-in (`auth.tsx`), the app store (`store.tsx`), the drop-off being recorded (`dropoff.tsx`), types |
| `src/lib/` | Drop-off rules, hashing, EPR maths, number formatting |
| `src/data/` | Fictional pilot data |
| `src/i18n/` | English and Bangla text |

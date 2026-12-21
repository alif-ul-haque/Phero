# Phero (ফেরো) app: setup and user guide

[![Live demo: phero-rho.vercel.app](https://img.shields.io/badge/Live%20demo-phero--rho.vercel.app-0f7b5f?style=for-the-badge&logo=vercel)](https://phero-rho.vercel.app/)

> ### 🌐 Live demo: **[phero-rho.vercel.app](https://phero-rho.vercel.app/)**
> Everything in this guide works on the live site, in any browser, with nothing to install. Running it locally ([section 1](#1-run-it-locally)) is optional.

This folder holds the Phero web app. It is a **React 19 + TypeScript** app built with **Vite**, styled with **Tailwind CSS** and **shadcn/ui-style** components, with **React Router**, **TanStack Query**, **i18next** (English and Bangla), **Recharts** and **react-leaflet**. The folder is still called `mockup` from Round 1.

**The app has two modes**

| | With the server (`api`) | In the browser only (`local`) |
|---|---|---|
| Data | In the Phero database, the same on every device | In this browser's local storage |
| Photos | The AI models look at every photo | The demo pictures show results that the models gave before. Your own photos get no AI result. |
| Use it for | The real demo | Looking around without a server; the fallback |

`VITE_DATA_MODE=api` or `local` picks the mode. Without it, the app uses the server when `VITE_API_URL` is set, and the browser otherwise. `npm run dev` starts in the browser-only mode. The built app (`npm run build`) uses our public server, because `.env.production` holds its address. In both modes payouts are simulated, and one-time codes and SMS are shown on screen.

**Contents**

1. [Run it locally](#1-run-it-locally)
2. [Test accounts and sample data](#2-test-accounts-and-sample-data)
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

`npm install` in the repository root installs the app in `mockup/` for you. You can also run `cd mockup` and then `npm install` there. Both work.

### Start

All commands work from the repository root or from inside `mockup/`.

| What | Command | Then open |
|---|---|---|
| Development server, reloads on every save | `npm run dev` | http://localhost:5173 |
| Production build (type-checks first) | `npm run build` | output in `mockup/dist/` |
| Serve the production build | `npm run preview` (after `npm run build`) | http://localhost:4173 |
| Type-check only | `npm run typecheck` | |

Stop the server with **Ctrl + C** in the terminal.

This starts the browser-only mode. To start the whole demo with the database and the AI models, run `bash infra/scripts/demo_local.sh` from the repository root: see the [main README](../README.md#everything-on-one-computer-without-docker). To use an API that runs already:

```bash
VITE_API_URL=http://localhost:8000 npm run dev
```

| For developers | Command (in `mockup/`) |
|---|---|
| Make the API types again after the API changed (the API must run) | `npm run gen:api` |
| Record the results of the demo pictures again for the browser-only mode (the API must run) | `npm run record:demo` |
| Compare the agent step and reason names with the backend | `npm run check:agent` |
| Browser tests without a server (builds the app first, uses Chrome) | `npm run e2e` |
| Browser tests against the whole demo (after `demo_local.sh reset`) | `BASE_URL=http://localhost:5173 npm run e2e` |

### Open it on your phone (same Wi-Fi)

The shop app is designed for a phone. To try the camera:

```bash
cd mockup
npx vite --host
```

Vite prints a **Network** address such as `http://192.168.0.12:5173`. Open it on a phone on the same Wi-Fi. **Take photo** then opens the phone camera. In this mode the photos stay on the phone. Phone browsers give the location only on `https` pages, so use the hosted site to test the location check.

### Offline

Fonts and all libraries are bundled, so after `npm install` the app works without internet. Only the map tiles need a connection.

The built app (`npm run build`, and the hosted site) also keeps its own files on the phone after the first visit, so it opens without a signal. Drop-offs and money always come from the server. While developing, nothing is kept.

---

## 2. Test accounts and sample data

These accounts are also listed under **Pilot test accounts** on the login page, below the form. Click an account: the app opens its tab and fills in the phone number, or the email and password. Then click **Send code** (shopkeeper) or **Log in** (brand, admin).

| Role | How to log in | Lands on |
|---|---|---|
| Shopkeeper: Jamal Store | Phone `01711-000014`, then the 6-digit code from the on-screen SMS | `/shop` |
| Brand / PRO: Shonali Consumer Products Ltd. | Email `brand@shonali.example`, password `shonali2026` | `/brand` |
| Admin: Phero operations | Email `admin@phero.example`, password `phero-admin` | `/admin` |

Useful collectors at Jamal Store: Rokeya `01712-344521`, Shefali `01819-552310`.

The browser-only mode also has two shops that wait for approval (Moyna Store and Taj General Store) and a few earlier drop-offs. The server has more history, so that the brand dashboard shows several months. All of it is made up.

To start again:

- **Browser only:** log in as admin and click **Reset pilot data on this device** at the bottom of the Overview page.
- **Demo on one computer:** stop it with Ctrl + C, then run `bash infra/scripts/demo_local.sh reset`.
- **Docker:** `make demo-reset`.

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
- The **বাংলা / English** button switches the language of the welcome page, login, sign-up and the whole shop app. The app starts in Bangla. Your choice is remembered. The brand and admin consoles are in English.

---

## 4. The welcome page

Address: `/`

| Part | What it does |
|---|---|
| Header | **English / বাংলা** switches the language. **Log in** opens `/login`. **Sign up** opens `/signup`. |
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
3. Click **Send application**.
   - If a field is missing or a box is unticked: *Fill in every field and tick both boxes.*
   - If the number is already registered: *This number is already registered. Log in instead.*
4. An SMS notification slides in at the top of the screen: *Phero: your login code is 123456…* (the code changes each time). **Tap the notification** to fill in the code, or type it into the box.
5. Click **Verify and log in**.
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
2. Type the **Email** and **Password** (see [test accounts](#2-test-accounts-and-sample-data)) and click **Log in**.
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
- **Collection bin**: how full the shop's bin is
- **Today's drop-offs**: tap any row to open that drop-off.

### New drop-off (`/shop/new`)

1. **Collector's phone number**: click the field to see the list of **Registered collectors** at your shop (name and number). Click a collector to fill in their number; you can also use the arrow keys and Enter. Typing digits narrows the list. For a collector who is not in the list, type their full 11-digit number.
   - A registered collector shows *Found: Rokeya · bKash ready*. Their preferred reward is selected for you.
   - An unknown number opens a yellow box, **New collector: register them with this drop-off**. Enter the **Collector's name** and, if it differs from the phone number, the **bKash number for payouts**. The collector is registered when you submit.
2. The photos and the weight. There are two ways:
   - **Demo pictures:** tap one picture. It fills in both photos and the weight, and uses the shop's own location.
   - **Your own photos:** **Take photo** of the mat with all four corners, then of the scale display. Type the kg that you read on the scale.
3. Tick **Everything in the bag is on the mat** only if that is true. The weight is then also compared with the items in the photo.
4. **Pay the collector by**: **bKash** or **Shop discount**.
5. Click **Check and pay**. If something is missing: *Add both photos and the weight first.*

The next screen shows the steps of the agent while they happen. Then the drop-off page opens with the result:

| Result | When | What happens |
|---|---|---|
| **Paid** | All checks pass | The collector gets the money and an SMS. The page shows the items found on the photo, the brand shares, all checks, your commission and the ledger entry. |
| **Held for review** | For example: the typed weight is more than 5% away from the scale photo, the phone is too far from the shop, or the collector is over 15 kg or 5 drop-offs today | No money moves until an admin decides. |
| **Blocked** | The same photo or the same pile was used before | No money is sent. |
| **Take the mat photo again** | The photo is blurred or dark, or the mat is not fully in the photo | The weight and the collector are kept; only a new photo is needed. After two retakes a person looks at it. |

| Demo picture | Shows |
|---|---|
| **Pile 1** to **Pile 8** | A normal drop-off that is paid |
| **Same pile again** | Pile 1 photographed a second time: blocked. Send Pile 1 first. |
| **Wrong weight** | The scale shows 2.90 kg, but 5.20 kg is typed: held |
| **Blurred photo** | Asks for a new photo; tap **Sharp photo** there |

Every pile works once. After that it is a duplicate, also for another collector. Reset the data to use it again.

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

The collector's record of the last **30 or 90 days**: earnings, kg, active days, an income chart and recent drop-offs. **Prepare to share (with their consent)** checks the record against the ledger; then you can print it or save it as a PDF.

### Earnings (`/shop/earnings`)

- Your commission this month and the kg behind it (Tk 3 per kg, paid on the 1st)
- **Today**: each paid drop-off and its commission. Tap one to open it.
- **Earlier this month**

---

## 8. Brand / PRO console

Address: `/brand`. The menu at the top has **Dashboard**, **EPR report** and **Audit links**. Your name and **Log out** are on the right.

### Dashboard (`/brand`)

- Buttons: **Export CSV** downloads the progress figures. **Share audit link** opens Audit links. **Open EPR report** opens the report.
- Collected this EPR year, flexible packaging against the 15% target, verified drop-offs, partner shops
- **Collection vs target**: one bar per EPR category (flexible, rigid, single-use, EPS foam, other). The dashed line marks how much of the year has passed.
- **Collected per month**: a bar chart
- **Partner shops** map: a bigger circle collected more of your packaging. Click a circle for details. The map needs internet.
- Tables: by thana, end of life, collected by SKU
- **Ask the EPR agent**: type a question in English or Bangla, or tap an example. The answer comes with the clauses of the guideline it is based on. This needs the server.

A new brand account sees its first steps instead, because it has no packs on the weighing table yet.

### EPR report (`/brand/report`)

The report a brand or PRO files: summary, collection against target, where the material went, collected by SKU, evidence and audit trail, and sources. **Download PDF** gets the report from the server; in the browser-only mode, **Save as PDF** opens the print dialog. **Dashboard** goes back.

### Audit links (`/brand/share`)

1. Click **Create link**. A new link appears: `…/verify/<token>`.
2. **Copy** copies it. For safety the address is shown only until you leave or reload the app. Send it to an auditor, your PRO or the Department of Environment.
3. **Open** opens the read-only view in a new tab: see [section 10](#10-read-only-audit-link).
4. **Revoke** turns a link off. After that it shows *This link is not valid*.

---

## 9. Admin console

Address: `/admin`. The menu at the top has **Overview**, **Shops**, **Review queue**, **Pickups**, **Brand accounts** and **Ledger**.

### Overview (`/admin`)

- Four tiles, each linking to its page: **Shops waiting for approval**, **Held drop-offs to review**, **Bins due for pickup**, **Brand / PRO accounts**. A yellow dot means something is waiting.
- **Needs a decision**: new shops and held drop-offs. Click one to open it.
- **Latest drop-offs**
- **Reset pilot data on this device** (browser-only mode) restores the starting data after a confirmation.

### Shops

Address: `/admin/shops`.

- **Waiting for approval**: one card per application with owner, phone, address and location. Click **Approve** and the shop can take drop-offs straight away. Click **Reject** and the shop cannot log in.
- **All shops**: every approved or rejected shop with its bin fill and paid kg.

### Review queue (`/admin/review`)

1. Pick a drop-off in the **Held** list on the left.
2. On the right are its photos, the checks that held it and its ledger entries. A yellow box shows why it was held and what approving would pay.
3. Write a note. It is required for both decisions.
4. **Approve and pay** pays the collector for the typed weight. **Reject** pays nothing. The collector gets an SMS either way.
5. Decided drop-offs move to **Decided today**. The shop sees the decision on that drop-off's page.

### Pickups (`/admin/pickups`)

- The shops whose bins will be full within a day, worked out from what each shop collected on the last days
- **Bins**: fill, kg in the bin, kg per day and the expected fill in 24 hours, with a status per shop (**OK** or **Due** above 85%)
- **Plan the route** makes one van trip through the shops that are due, and draws it on the map.
- At each stop, check the kg and click **Picked up**. The bin of that shop is empty again.
- Then click **Delivered**. Phero suggests the place that fits the plastic, for example energy recovery for sachets. Both steps are written to the ledger.
- A route with every stop delivered moves to **Finished routes**.

### Brand accounts (`/admin/brands`)

1. Fill in **Company or PRO**, **Contact person** and **Login email**.
2. Click **Create account**. A green box shows the email and a **temporary password**, shown once, with a copy button.
3. The brand can now log in on the **Brand / PRO** tab with that email and password.

### Ledger (`/admin/ledger`)

- **Ledger entries**: every event in order. Click a row to see its details.
- **Verify the ledger**: **Verify hash chain** walks the chain and reports *Chain intact* or the first broken entry.

---

## 10. Read-only audit link

Address: `/verify/<token>`. It needs no login.

Anyone with a link from a brand sees **Collection evidence and ledger**: the batches, the checks and hashes, and the **Verify hash chain** button. They cannot change anything, and they see no names or phone numbers. A revoked or unknown link shows *This link is not valid*.

In the browser-only mode, links work only in the browser where they were created.

---

## 11. A full walkthrough across all roles

This takes about ten minutes and touches every role.

1. **Welcome.** Open http://localhost:5173 and read the page. It starts in Bangla. Click **English**, because the steps below use the English names.
2. **Shopkeeper.** Click **Log in**. On the **Shopkeeper** tab, enter `01711-000014`, click **Send code**, tap the SMS and click **Verify and log in**.
3. **A paid drop-off.** Tap **New drop-off** and enter `01712-344521` (*Found: Rokeya*). Tap **Pile 1**, then **Check and pay**. The money is sent to Rokeya. Click **Open Rokeya's Passport** to see the 30-day record.
4. **A blocked drop-off.** Do the same with **Same pile again**: *Blocked: this pile was used before*.
5. **A new collector and a held drop-off.** Tap **New drop-off**, enter a new number such as `01799-000777`, and type a name in the yellow box. Tap **Wrong weight**, then **Check and pay**: *Held for review*.
6. Check **Home**, **Collectors** and **Earnings**, then log out (top-right icon).
7. **Register a shop.** Click **Sign up**, fill in the form, tick both boxes, click **Send application**, tap the SMS and click **Verify and log in**. You see **Application received**. Log out.
8. **Admin.** **Log in** → **Admin** tab → `admin@phero.example` / `phero-admin`.
   - **Shops**: **Approve** your new shop.
   - **Review queue**: open the drop-off with the wrong weight, write a note, and approve or reject it.
   - **Brand accounts**: create an account and note the temporary password.
   - **Ledger**: click **Verify hash chain**.
   - Log out.
9. **The new shop.** Log in with the number you registered in step 7. It now has the full shop app. Log out.
10. **Brand.** **Log in** → **Brand / PRO** tab → `brand@shonali.example` / `shonali2026`. Look at the dashboard and map, ask the EPR agent a question, click **Open EPR report** and **Download PDF**. Then go to **Audit links**, click **Create link** and **Open**. The link works without a login. Back in Audit links, click **Revoke** and reload the link: it is refused.
11. Optional: log in with the brand account you created in step 8. It shows the onboarding steps.

---

## 12. Rules the app applies

| Rule | Value |
|---|---|
| Collector payout | Tk 12 per kg |
| Shop commission | Tk 3 per kg, paid monthly |
| Daily limits per collector | 15 kg and 5 drop-offs. Above them, the drop-off is held. |
| Weight check | The typed kg must be within ±5% of the scale photo, or the drop-off is held. |
| Duplicate | The same photo, or the same pile photographed again, is blocked. |
| Admin approval of a held drop-off | Pays the typed weight |
| Bin | A pickup is due above 85%. |
| Ledger | Every event is an entry whose hash covers the hash of the entry before it. |
| Brand split of a batch | `kg_b = W × n_b·g_b / Σ n_k·g_k`: the batch weight split by each brand's item count × unit weight in the mat sample. Items without a known brand are reported as unattributed. |

With the server, the backend applies these rules and its settings decide the limits. The browser-only mode has a simple copy of them.

---

## 13. Troubleshooting

| Problem | Fix |
|---|---|
| `npm error enoent Could not read package.json` | You are in a folder without a `package.json`. Run the commands in the repository root (`Phero/`) or in `Phero/mockup/`. |
| `npm install` fails or Vite will not start | Check `node -v`: Node.js 20.19 or newer is needed. |
| Port 5173 is busy | Vite picks the next free port and prints it. Use the address it shows. |
| A page sends me back to `/login` | That page belongs to a role you are not logged in as. Log in with the right tab. |
| A page sends me to my own home page | You are logged in as a different role. **Log out** first. |
| *No connection to the Phero server* | The app was built for the server mode, but the API does not answer. Start it, and check `VITE_API_URL` and the server's `CORS_ORIGINS`. |
| A demo picture is blocked | It was used before. Reset the data ([section 2](#2-test-accounts-and-sample-data)). |
| A new shop's tabs keep returning to Home | The shop is not approved yet. Approve it as admin under **Shops**. |
| The SMS with the code disappeared | It hides after 30 seconds. Click **Use a different number** and ask for a new code. |
| The map is grey | The map tiles need internet. Everything else works offline. |
| I want the starting data back | See [section 2](#2-test-accounts-and-sample-data). In the browser-only mode you can also clear this site's data (local storage keys `phero.local.v4`, `phero.session.v2`, `phero.lang`). |
| Accounts I created are missing on another device or browser | The browser-only mode keeps its data in one browser. Use the server mode. |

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
| `src/api/port.ts` | `PheroApi`: everything the pages can ask for |
| `src/api/http/`, `src/api/local/` | Its two versions: with the server, and in the browser only |
| `src/api/hooks.ts` | TanStack Query options and hooks for the pages |
| `src/state/` | Sign-in (`auth.tsx`) and the drop-off being recorded (`dropoff.tsx`) |
| `src/lib/` | Photos, demo pictures, hashing, number and time formatting |
| `src/data/` | Test accounts and the recorded results of the demo pictures |
| `public/demo/` | The demo pictures, made by `ml/src/phero_ml/demo_photos.py` |
| `src/i18n/` | English and Bangla text |

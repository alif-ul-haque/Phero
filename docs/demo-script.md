# Demo script (8 minutes)

For the person who clicks and the person who talks. Based on the plan in [buildplan.md §14](buildplan.md#14-demo-day-plan), with the demo pictures that are in the app. Everything here works without internet, except the streets on the two maps.

## Before you go on stage

1. Plug in the laptop. Turn off sleep mode, updates and notifications.
2. Start with fresh sample data: `bash infra/scripts/demo_local.sh reset`. Wait until it prints the address.
3. Open three browser windows and log in. The login page has a button for each sample account.
   - **Shop:** Jamal Store. Make this window narrow, like a phone.
   - **Brand:** `brand@shonali.example`
   - **Admin:** `admin@phero.example`
4. Do not send any demo pile before the demo. Each pile can be paid only once. If you did, run `reset` again.
5. Have the recorded video ready on the laptop and on a USB stick.

## The demo

| Time | Window | Do this | Say this |
|---|---|---|---|
| 0:00 | none | Hold up one empty sachet | "Nobody buys this. A picker earns nothing for it, so it stays in the drain. Since August 2026, the brand that made it must collect it. Phero connects the two, through the shop on the corner." |
| 0:45 | Shop | **New drop-off**. Phone `01712-344521`. Demo pictures: **Pile 1**. **Check and pay** | "The shop takes two photos and types the weight. Now you see the agent work, step by step." |
| 1:30 | Shop | The result opens. Point at the boxes and the brands | "It found the items and read the brands. What it cannot read stays *unattributed*. We never guess a brand." |
| 2:30 | Shop | Point at the SMS on the screen. Open the collector's passport | "The collector is paid at once and gets a Bangla SMS. Payment and SMS are simulated today." |
| 3:15 | Shop | New drop-off, same phone, **Same pile again** | "Somebody tries to sell the same pile twice, with a new photo. Blocked. No money." |
| 3:50 | Shop | New drop-off, **Wrong weight** | "The scale shows 2.90 kg, the shop typed 5.20. The agent is not sure, so it asks a person." |
| 4:15 | Admin | **Review queue**, open it, write the reason, **Reject**. Do not approve: that would pay for the typed 5.20 kg | "The weight is wrong, so a person says no, and the reason is kept. No language model ever decides about money." |
| 4:45 | Brand | Dashboard. Then **EPR report**, download the PDF | "The brand sees its own kilograms against the 15% target, and gets the report it must file." |
| 5:15 | Brand | Click the question about city-corporation collections | "The assistant answers from the guideline and shows the clause." |
| 5:45 | Admin | **Ledger**, **Verify hash chain** | "Each entry is locked to the one before it. We changed 100 entries in a test. The check found all 100." |
| 6:30 | Admin | **Pickups**, **Plan the route**. Click **Picked up** and **Delivered** on the first stop | "Bins that are full soon go on one van route. Sachets go to energy recovery, bottles to a recycler." |
| 7:15 | none | Last slide with the numbers | Say only numbers that are in our results. Say which pictures they come from. |

## Be honest about this

Judges will ask. Answer before they find out.

- The piles in the app are **put together by our team** from pictures of single items. They were not taken in a shop. The app says so too.
- The companies and shops are **made up**. Payments and SMS are **simulated**.
- The test with real photos from shops comes **after the demo**.

## When something goes wrong

| Problem | Do this |
|---|---|
| A pile is blocked, but should be paid | It was used before. Take another one: piles 2 to 8 are all paid. |
| A clean pile is held | One collector can bring at most 5 drop-offs and 15 kg a day. Use another phone number, for example `01712-344529`. |
| The page shows *No connection* | Look at the terminal. Stop with **Ctrl + C** and start `bash infra/scripts/demo_local.sh` again. The data stays. |
| The map has no streets | No internet. The shops and the route are still there. Go on. |
| The laptop dies | The second laptop, or [phero-rho.vercel.app](https://phero-rho.vercel.app), or the video. |

## Likely questions

| Question | Short answer |
|---|---|
| What stops a shop from typing a wrong weight? | The photo of the scale is read and compared. The kilograms must also fit the items, and there is a limit per collector and day. If something does not fit, a person looks at it. |
| What if somebody shows the same pile twice? | The same photo and a new photo of the same pile are found. A pile that was spread out again in new places is mostly **not** found yet. The weight and the daily limit are the protection there. |
| Is this just ChatGPT? | No. Our own models find the items and read the brands, and rules decide about money. A language model is only used to write answers about the guideline, and its numbers are checked. |
| Why not a blockchain? | One operator keeps the record, and an auditor can check it. A chain of hashes gives that without the cost. |
| What if somebody changes the database? | The check shows the first entry that was changed. Somebody with full access could still write the whole chain again. Publishing the last hash every day would stop that. This is planned. |

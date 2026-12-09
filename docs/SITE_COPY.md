# Public site copy

Text for the marketing, journal and legal pages. It describes what is built. Change it here first when the product changes. The legal pages are a plain-language draft for a prototype, not reviewed by a lawyer, and each one says so.

Not available yet, so never claim it: a contact address, a retention period, self-serve deletion, a working newsletter, live payments, live ONDC listing, an independent security audit.

## Navigation

Header: Shop · Our story · Journal · How it is verified · [Sign in to sell].
Footer columns:
- Buy: Shop, Bulk inquiry, How it is verified
- Make: Sign in, How it works
- Company: Home, Our story, Journal
- Legal: Privacy policy, Security, Terms of service, Cookie settings

Footer line: The maker's signature, carried to the buyer.
Footer note: Prototype. Payments are in test mode.

## Newsletter

Heading: Notes from the loom
Body: New journal entries, by email. Not often.
Field: Email address · Button: Subscribe
On submit: "The newsletter is not open yet. Your address was not saved."

## Our story (`/about`)

Title: A signature is a promise

Hastakshar means signature. We are building it for people who make things by hand and sell them through someone else.

**What we saw.** A handwoven piece can pass through several hands before it is sold. Along the way the maker's name falls off, the story is rewritten, and the price is set by someone who did not spend the days at the loom.

**What we are building.** A helper you talk to in your own language. It turns what you say and show into a listing, works out a price from your own costs, and reads it back to you. Nothing happens until you say haan.

**Three rules we will not trade.** Only what is true goes on a listing. Every commitment waits for the maker. No price goes below the maker's cost.

**Where we are.** Hastakshar is a prototype made by The Legendary Tea Party for a hackathon on agentic AI. Parts of it are not connected yet, and the pages say so where that is the case.

## Journal (`/journal`, `/journal/[slug]`)

Intro: How Hastakshar works, and why. By the Hastakshar team.

### price-starts-at-your-cost — Why the price starts at your cost (10 December 2026)

Lead: Before asking what the market will pay, work out what the piece cost to make.

A price is usually quoted the other way round. A buyer names a figure, and the maker decides whether they can live with it. Days at the loom are rarely counted.

Hastakshar adds up three things first: material, hours multiplied by an hourly wage, and overheads. That total is the cost floor. The sum is done by ordinary code, not by a language model, so the same inputs always give the same number.

Only then does it look at comparable listings, and each comparable keeps its source and the date it was seen. If there are none for a craft, no market range is shown.

For bulk requests the line is higher: the floor plus fifteen percent. A large order ties up looms for weeks, and a mistake costs more.

### what-truth-lock-leaves-out — What we leave off a listing (10 December 2026)

Lead: A listing is only useful if the buyer can believe it.

Words like "natural dye" and "pure silk" sell. They are also easy to add. Hastakshar lists a detail only when it has something behind it: the maker's own words, a measurement, or a photo that shows it.

If nothing supports a claim, it stays off the listing and the maker is asked. Photos are never generated or retouched to change how the cloth looks.

This has limits. The system cannot test a fibre in a laboratory. It can only record who said what, and refuse to say more than that.

### what-a-signed-card-proves — What a signed story card proves, and what it does not (10 December 2026)

Lead: Scan the card. Then read this.

When a maker approves a listing, Hastakshar signs a record of it: the piece, the maker, the claims, fingerprints of the photos and the time of approval. The story page checks that signature each time it is opened.

A good signature means the record came from Hastakshar and has not been changed since. If the check fails, the page says so.

It does not mean the cloth was inspected. It is not a Geographical Indication mark, a Handloom Mark or any government certificate. It tells you what the maker told us, and that nobody altered it afterwards.

## Privacy policy (`/privacy`)

Draft for a prototype · last updated 10 December 2026 · not reviewed by a lawyer.

**What we collect from makers.** Phone number; name, village, craft, looms, days per piece and wage; voice recordings and their transcripts; typed messages; photos; prices; and your haan or na answers.

**What we collect from buyers.** The name and contact you type into an order or bulk request, and what you asked for.

**What we use it for.** Running your account, preparing listings and prices, carrying out only what you approved, and keeping a record of approvals.

**Who else processes it.** Google's Gemini service turns speech into text and text into speech, and processes text to understand it and word replies. Razorpay handles payments, in test mode only. Photos and recordings are kept in our own file storage.

**What is public.** For a published piece: the maker's name, village or cluster, story, photos, claims and price. Never the phone number.

**How long we keep it.** A retention period has not been set. Approval records and completed orders are kept as a permanent record. There is no self-serve deletion yet.

**What we do not do.** No advertising, no analytics trackers, no selling of data.

## Security (`/security`)

Title: How we protect your work and your word

- **Your approval is tied to the exact terms.** What is read to you is fingerprinted. Only those terms can be carried out.
- **Silence is not yes.** A no is checked before a yes, and an unclear answer is asked again.
- **Each maker sees only their own data.** Every request is limited to the signed-in maker.
- **Signed records.** Published pieces carry an Ed25519 signature that anyone can check.
- **Sign-in.** By phone and one-time code, with limits on repeated attempts. In this prototype the code is shown on screen and no SMS is sent.
- **Admin access is read-only for decisions.** An administrator cannot approve or price anything for a maker, and sees phone numbers masked.

**Not done yet.** No independent security audit. Please do not enter real payment details.

**Reporting a problem.** A reporting address will be published before launch.

## Terms of service (`/terms`)

Draft for a prototype · last updated 10 December 2026 · not reviewed by a lawyer.

1. **This is a prototype.** It may change, stop or lose data. Do not depend on it for your livelihood yet.
2. **Payments are test payments.** No money moves and nothing is shipped through this prototype.
3. **Makers.** Tell us only what is true about your work, and use only photos of your own pieces. Nothing is published or committed without your haan.
4. **Buyers.** A listing records what the maker said and showed. A signature is not a certificate of authenticity.
5. **Content.** Your photos, words and stories remain yours. By publishing a piece you let us show them on its listing and story card.
6. **Acceptable use.** Do not copy another maker's work as your own, send automated requests, or try to reach data that is not yours.
7. **Liability and law.** To be set out before any public launch.

## Cookie settings (`/cookies`)

Title: What is stored on your device

We set no advertising or analytics cookies, so there is nothing to opt in to.

| Item | Why | When it goes |
| --- | --- | --- |
| Sign-in session (`hastakshar.session`, browser storage) | Keeps you signed in | When you sign out |
| Chosen language (`hastakshar.locale`, browser storage) | Shows the app in your language | When you clear it |
| Messages waiting to send (browser database) | Keeps voice notes safe without a network | After they are sent |

Button: Clear everything stored on this device (asks first: "You will be signed out and unsent recordings will be lost.")

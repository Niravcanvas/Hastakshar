# Market research (2026-12-09)

Web research done for the rethink. Figures are as reported by the cited source; where sources disagree it says so. Verify anything that goes on a slide against the primary source.

## 1. Size of the opportunity

| Fact | Figure | Source |
| --- | --- | --- |
| Handloom + handicraft workers in India | ~64.66 lakh | PIB / Drishti summary of Ministry of Textiles material |
| Handloom weavers + allied workers | 26.7 lakh + 8.5 lakh; 71% women, ~90% rural | 4th All India Handloom Census 2019–20 (used in our deck) |
| Indian handicrafts market | ~USD 5.16 bn (2026) → USD 8.58 bn (2035), 5.65% CAGR | IMARC |
| Same, other estimate | USD 4.86 bn (2025) | Ken Research (different base; don't combine with IMARC) |
| Handicraft exports FY26 | ₹15,855 crore, +6.1% (fastest textile segment) | PIB, Jul 2026 (in deck) |
| Genuine vs fake handloom price gap | 50–100% of product cost | Kosha co-founder via Tata Trusts |

**Gap:** no reliable published figure for the *share of retail price reaching the artisan*. Our deck's "≈ ₹270/day value added" comes from IHD & Crafts Council *Economics of Indian Craft* (May 2026). This is also why "share of final price reaching the artisan" is our own impact metric — we would be measuring it.

## 2. Landscape: who else is here

### Public rails (we plug into these, we don't fight them)

| Player | What it is | Relevance to us |
| --- | --- | --- |
| **ONDC / DigiHaat** | DPIIT's own buyer app on ONDC, launched Mar 2026 for artisans, farmers, SHGs; target ~10 crore small producers. A **beta AI toolkit** for vernacular cataloguing and listings from photos is in development. | Biggest overlap *and* biggest opportunity. Hastakshar should publish to ONDC as a seller app (BPP). Our edge over their toolkit: approval gate, fair-price floor, bulk-deal protection, signed provenance — not just "photo → listing". |
| **India Handmade** (Ministry of Textiles, Digital India Corp.) | Government marketplace since 2023; **zero commission**, free shipping; sellers without GST can join with an Enrolment ID (intra-state only). Aims to onboard 60 lakh+ artisans. | Another destination for Bazaar. Shows commission is not the artisan's main barrier — *listing effort, pricing and trust* are. |
| **WhatsApp Business Platform** | Per-message pricing since Jul 2025; service replies to customer-initiated chats largely free / 1,000 free a month; utility ~₹0.12–0.25, marketing ~₹0.86–0.95 per message in India (BSP-dependent, +18% GST). | Artisan-side conversation is customer-initiated → cheap. Order notifications are utility messages → paise each. |

### Marketplaces and social enterprises

| Player | Model | Note |
| --- | --- | --- |
| Amazon Karigar | Marketplace program, ~12 lakh artisans listed (reported), ~8% fees | Needs digital skills; no story, no price protection. |
| Flipkart Samarth | Onboarding program for artisans/weavers | Same. |
| GoCoop | Cooperative marketplace, ~12–15% commission (2017 data) | B2B-friendly; dated figures. |
| Okhai (Tata) | Drop-ship, brand margin; grew 2,300 → 24,000 artisans in the pandemic | Curated brand, not a tool for the artisan. |
| iTokri | Warehouse + fulfilment; artisans set prices | Curated. |
| Jaypore | Curated retailer | Curated. |

### Provenance and anti-counterfeit

| Player | What | Note |
| --- | --- | --- |
| **Kosha.ai** | IoT device on the loom + AI detects handloom vs powerloom; 1,100+ weavers, ~150 brands (Co-optex, Taneira, Aadyam); pilot with Tata Trusts' Antaran; praised in Mann Ki Baat. | Hardware-based, B2B. We are phone-based and artisan-first. Partner, not rival: a Kosha loom record could be one more piece of evidence in Pehchaan. |
| Handloom Mark / GI tags | Government marks | Weak enforcement; AI-generated Patola prints from Surat (Dec 2025) show the threat. |
| TCS "Bridgital Loom", IIT Delhi AI-handloom dept | AI for design-to-loom | Context: AI is entering the craft from the *production* side; nobody is defending the *maker's* identity and price. |

### Other AI-for-artisans projects (hackathon-level)

- **KARIGAR AI** (GAVS/Tech4Bharat Hackathon 2026, open source): voice onboarding (Marathi, Hindi, Tamil, Telugu) via Bhashini, storytelling, pricing, negotiation. **Closest clone of our idea.**
- **Artisan-AI** (open source): voice cataloguing in 5 languages, price estimation, demand prediction.
- **AITRYST**: web app, voice in 4 languages → descriptions, image enhancement, pricing, QR microsite. Claims 1,000+ artisans (unverified). Note: it *enhances images* — exactly what our Truth-Lock forbids.

**Takeaway:** "voice → AI listing → price suggestion" is now table stakes. Judges will likely have seen it. What none of these show convincingly:

1. **The artisan stays in charge** — a gate that cannot be bypassed, proven by a demo of "nahi" being respected and a counter-offer waiting for haan.
2. **A defensible price** — a deterministic cost floor the artisan can explain, with the agent *refusing* to go below it.
3. **Bulk-deal protection** — capacity-aware counter-offers (Saudā) instead of just accepting orders.
4. **Honest listings** — Truth-Lock: no image "enhancement", every claim traced.
5. **Signed provenance** — a QR that proves *this maker, this piece*, timely given AI-generated fakes.

These five are our pitch. See `docs/DECISIONS.md` D-01.

## 3. Technology options checked

| Need | Options | Finding |
| --- | --- | --- |
| Indic STT | Sarvam **Saaras** (22–23 langs, ~₹0.49/min ≈ ₹30/hr); Groq `whisper-large-v3-turbo` (fast, good Hindi, weaker on others); AI4Bharat **IndicConformer** (22 langs, MIT, self-host); Bhashini APIs (govt; onboarding process unclear) | Sarvam is the best quality/effort trade-off for a demo across languages; Groq Whisper as fallback; IndicConformer if we must self-host. |
| Indic TTS | Sarvam **Bulbul v4** (~₹2 per 1,000 chars; v3 EOL Nov 2026); AI4Bharat **IndicF5** (11 langs, gated weights); Piper (few Indic voices); browser `speechSynthesis` | Sarvam primary, browser TTS as zero-cost fallback. Drop Piper from the product path. |
| LLM | Groq `qwen/qwen3.8-27b` (~0.5 s, free tier 30 rpm / 1,000 rpd), `gpt-oss-120b`; Sarvam 105B (₹15/₹60 per M tokens, Indic-native) | Keep Groq Qwen for agents. Sarvam LLM worth a quick test for native-language replies. Free tier limits matter for a live demo — budget a paid key. |
| Commerce | ONDC via a seller app / BPP (Beckn); India Handmade; WhatsApp catalog | For the hackathon: generate valid Beckn `on_search` catalog payloads + a sandbox/mock; don't claim live ONDC listing unless we actually register. |

*Credit and price figures for Sarvam vary across sources; check sarvam.ai pricing before relying on them.*

## 4. Field questions still unanswered (from the deck, slide 12)

1. Who buys now, and how does their price compare with retail? → Mol's band, impact baseline.
2. What happened the last time they sold online? → Darpan coaching, onboarding.
3. What makes their craft distinct, in their own words? → Kahani script.
4. How do they price a piece? → Mol's inputs.
5. What did the last bulk order require? → Saudā rules.
6. Who handles phone and payments at home? → co-pilot roles, voice approval.

Even 3–5 real artisan conversations (phone calls are fine) would give us quotes and numbers for the demo. Worth assigning to someone this week.

## Sources

- [ONDC's DigiHaat brings artisans, farmers onto digital commerce grid (NewsGram, Mar 2026)](https://www.newsgram.com/business/2026/03/27/ondcs-digihaat-brings-artisans-farmers-onto-digital-commerce-grid)
- [DigiHaat 'Sahkar Se Samriddhi' store (DD India, Jun 2026)](https://ddindia.co.in/2026/06/digihaat-launches-sahkar-se-samriddhi-store-on-ondc-platform/)
- [India Handmade — DIC](https://dic.gov.in/indiahandmade/) · [PIB factsheet](https://pib.gov.in/FactsheetDetails.aspx?Id=150719) · [Drishti IAS summary, Jul 2026](https://www.drishtiias.com/daily-updates/daily-news-analysis/indiahandmade-platform-promotes-indias-craft-heritage/print_manually) · [IANS on India Handmade](https://ianslive.in/indiahandmade-brings-over-64-lakh-artisans-into-digital-commerce--20260706161542)
- [IMARC India handicrafts market](https://www.imarcgroup.com/india-handicrafts-market) · [Ken Research](https://www.kenresearch.com/industry-reports/india-handicrafts-market)
- [Amazon Karigar (Rest of World)](https://restofworld.org/2024/amazon-karigar-india-handicraft-makers) · [How to sell handmade online in India 2026](https://indiapost.org/how-to-sell-handmade-products-online-india)
- [GoCoop (YourStory 2017)](https://yourstory.com/2017/02/gocoop-2) · [Okhai (YourStory)](https://yourstory.com/smbstory/indian-handicrafts-okhai-gujarat-weavers-artisans) · [iTokri about](https://itokri.com/pages/about)
- [Tata Trusts Horizons, Aug 2026](https://horizons.tatatrusts.org/2026/august/tata-trusts-horizons-advantage-artisans.html) · [Tata Trusts, Mar 2026](https://tatatrusts.org/media/media-reports/craft-gets-a-helping-hand) · [IndiaAI on KOSHA.ai](https://indiaai.gov.in/news/prime-minister-highlights-ai-innovations-in-handloom-and-sustainable-textiles)
- [Al Jazeera: Who owns India's textile traditions in the age of AI (Oct 2026)](https://aljazeera.com/features/2026/10/21/who-owns-indias-textile-traditions-in-age-of-ai-enabled-mass-production) · [AI-generated Patola prints (Gujarat Samachar)](https://english.gujaratsamachar.com/news/gujarat/surat-textile-units-flood-market-with-ai-generated-prints-of-patola-patan-artisans-outraged)
- [KARIGAR AI (GitHub)](https://github.com/sanketgudade/KARIGAR-AI-AI-Powered-Business-Assistant-for-Artisans-and-Weavers) · [Artisan-AI (GitHub)](https://github.com/tejapampana09/Artisan-Ai) · [AITRYST](https://aitrystt-nine.vercel.app/)
- [Sarvam AI pricing (Dograh)](https://www.dograh.com/hub/blogs/sarvam-ai-pricing) · [Sarvam STT pricing (Smallest)](https://smallest.ai/blog/sarvam-ai-speech-to-text-pricing) · [Sarvam 105B price cut](https://www.usagepricing.com/blueprint/activity/sarvam-ai-2026-10-15-sarvam-105b-price-cut) · [Sarvam API guide](https://masterprompting.net/blog/sarvam-ai-api-developer-guide-india-models-pricing)
- [awesome-voice-ai-india](https://github.com/MiraiMinds/awesome-voice-ai-india) · [Indian AI for Education list](https://github.com/lmo0317/Indian-AI-for-Education)
- [Groq free tier](https://free-llm.com/provider/groq-cloud) · [Groq on promptfoo](https://www.promptfoo.dev/docs/providers/groq/)
- [Meta WhatsApp pricing](https://developers.facebook.com/docs/whatsapp/pricing) · [MyOperator India 2026](https://myoperator.com/blog/whatsapp-business-api-pricing-india-2026) · [AiSensy 2026 update](https://m.aisensy.com/blog/whatsapp-api-new-pricing/)

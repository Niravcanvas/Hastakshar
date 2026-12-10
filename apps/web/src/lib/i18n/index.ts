import { BN_STRINGS, GU_STRINGS, TA_STRINGS, TE_STRINGS } from "./indicLocales";

export type SupportedLocale =
  | "hi-IN"
  | "mr-IN"
  | "ta-IN"
  | "bn-IN"
  | "te-IN"
  | "gu-IN"
  | "en-IN";

export const LOCALE_STORAGE_KEY = "hastakshar.locale";

export interface LanguageOption {
  code: SupportedLocale;
  htmlLang: string;
  nativeName: string;
  englishName: string;
}

export const LANGUAGE_OPTIONS: readonly LanguageOption[] = [
  { code: "hi-IN", htmlLang: "hi", nativeName: "हिन्दी", englishName: "Hindi" },
  { code: "ta-IN", htmlLang: "ta", nativeName: "தமிழ்", englishName: "Tamil" },
  { code: "bn-IN", htmlLang: "bn", nativeName: "বাংলা", englishName: "Bengali" },
  { code: "mr-IN", htmlLang: "mr", nativeName: "मराठी", englishName: "Marathi" },
  { code: "te-IN", htmlLang: "te", nativeName: "తెలుగు", englishName: "Telugu" },
  { code: "gu-IN", htmlLang: "gu", nativeName: "ગુજરાતી", englishName: "Gujarati" },
];

export const ENGLISH_OPTION: LanguageOption = {
  code: "en-IN",
  htmlLang: "en",
  nativeName: "English",
  englishName: "English",
};

export const ALL_LANGUAGE_OPTIONS: readonly LanguageOption[] = [
  ...LANGUAGE_OPTIONS,
  ENGLISH_OPTION,
];

export interface ChromeStrings {
  skipToContent: string;
  savedOnPhone: string;
  offlineMode: string;
  onlineReady: string;
  tabTalk: string;
  tabPieces: string;
  tabSales: string;
  tabProfile: string;
  loading: string;
  retry: string;
  notAvailableYet: string;
  errorGeneric: string;
  back: string;
  close: string;
  save: string;
  cancel: string;
  signOut: string;
  notSetYet: string;
  signInTitle: string;
  signInSubtitle: string;
  phoneLabel: string;
  phoneHint: string;
  sendCode: string;
  sendingCode: string;
  otpTitle: string;
  otpLabel: string;
  otpHint: string;
  verifyCode: string;
  verifyingCode: string;
  changePhone: string;
  resendCode: string;
  demoSignInNotice: string;
  rateLimitedWait: string;
  chooseLangTitle: string;
  chooseLangSubtitle: string;
  tapAgain: string;
  continueBtn: string;
  sayLanguage: string;
  listening: string;
  speakHint: string;
  talkHeading: string;
  speakLabel: string;
  stopLabel: string;
  holdOrTap: string;
  typeLabel: string;
  photoLabel: string;
  listenAgain: string;
  playingAudio: string;
  sendingTurn: string;
  typeNoteLabel: string;
  typePlaceholder: string;
  sendText: string;
  emptyTalkPrompt: string;
  onboardingPrompt: string;
  micUnavailable: string;
  clipTooLarge: string;
  repeatPrompt: string;
  retakePrompt: string;
  typeInsteadPrompt: string;
  pendingProposalHeading: string;
  changeLanguage: string;
  queuedNotice: string;
  youLabel: string;
  assistantLabel: string;
  haan: string;
  na: string;
  haanSub?: string;
  naSub?: string;
  haanYaNa: string;
  waitingAnswer: string;
  noPendingProposal: string;
  termsLocked: string;
  costFloor: string;
  marketBand: string;
  suggestedPrice: string;
  priceLabel: string;
  qtyLabel: string;
  deadlineLabel: string;
  noBandAvailable: string;
  darpanTitle: string;
  takePhoto: string;
  uploadFromDevice: string;
  uploadingPhoto: string;
  cameraUnavailable: string;
  photosLabel: string;
  noPhotosYet: string;
  onlyWhatsTrue: string;
  truthLockVerified: string;
  truthLockIncomplete: string;
  myPiecesTitle: string;
  newPieceBtn: string;
  piecesEmpty: string;
  sectionWaiting: string;
  sectionDraft: string;
  sectionApproved: string;
  sectionPublished: string;
  sectionSold: string;
  untitledPiece: string;
  pieceNotFound: string;
  backToPieces: string;
  previewStoryCard: string;
  noClaimsYet: string;
  noStoryYet: string;
  addPhotos: string;
  salesTitle: string;
  tabOrders: string;
  tabInquiries: string;
  ordersEmpty: string;
  inquiriesEmpty: string;
  ordersUnavailable: string;
  inquiriesUnavailable: string;
  stepAccepted: string;
  stepDispatched: string;
  stepDelivered: string;
  acceptOrder: string;
  markDispatched: string;
  markDelivered: string;
  buyerLabel: string;
  saudaLabel: string;
  requestedLabel: string;
  capacityLabel: string;
  counterOfferLabel: string;
  orderStatusPending: string;
  orderStatusAccepted: string;
  orderStatusDispatched: string;
  orderStatusDelivered: string;
  profileTitle: string;
  workshopDetails: string;
  loomsLabel: string;
  daysPerPieceLabel: string;
  fairWageLabel: string;
  languageSection: string;
  tapToChangeLanguage: string;
  voicePrivacyTitle: string;
  voicePrivacyBody: string;
  onboardedBadge: string;
  onboardingNeededBadge: string;
  onboardingQuestionCount: string;
  onboardingQ1: string;
  onboardingQ2: string;
  onboardingQ3: string;
  onboardingQ4: string;
  onboardingQ5: string;
  onboardingQ6: string;
  numberNeeded: string;
  youSaidLabel: string;
  looksRightNext: string;
  finishOnboarding: string;
  skipToTalk: string;
  didNotHearTitle: string;
  typeInsteadBtn: string;
  speakAgain: string;
  noInternetTitle: string;
  speakMoreHint: string;
  waitingToSendTitle: string;
  waitingToSendEmpty: string;
  sendNow: string;
  savedAtLabel: string;
  voiceClipLabel: string;
  textNoteShort: string;
  answerLabel: string;
  retakePhotoBtn: string;
  photoBlurryTitle: string;
  publishQuestionTitle: string;
  publishTitle: string;
  setPriceTitle: string;
  bulkOrderTitle: string;
  pieceLabel: string;
  publishedTitle: string;
  publishedSubtitle: string;
  sendCardBtn: string;
  saveCardBtn: string;
  homeBtn: string;
  cardLinkCopied: string;
  theyAskedLabel: string;
  loomCapacityLabel: string;
  bulkFloorLabel: string;
  suggestedReplyLabel: string;
  startSpeakingBtn: string;
  yourPhotoLabel: string;
  storyLabel: string;
  readyLabel: string;
  talkAboutThisBtn: string;
  takePhotosBtn: string;
  photoFullSlot: string;
  photoEdgeSlot: string;
  photoCloseSlot: string;
  photoMoreSlot: string;
  orderTitle: string;
  orderNotFound: string;
  inquiryNotFound: string;
  statusLabel: string;
  paymentLabel: string;
  acceptQuestion: string;
  noOrdersSubtitle: string;
  noInquiriesSubtitle: string;
  canMakeInDaysLabel: string;
  daysNeededLabel: string;
  myWorkTitle: string;
  myWorkSubtitle: string;
  myStoryCardsTitle: string;
  helpTitle: string;
  nameLabel: string;
  villageLabel: string;
  craftLabel: string;
  hourlyWageLabel: string;
  savedSuccess: string;
  privacyVoiceHeading: string;
  privacyVoiceBody: string;
  privacyHaanHeading: string;
  privacyHaanBody: string;
  privacyBuyersHeading: string;
  privacyBuyersBody: string;
  helpQ1: string;
  helpA1: string;
  helpQ2: string;
  helpA2: string;
  helpQ3: string;
  helpA3: string;
  cardsEmpty: string;
  cardScanHint: string;
  openStoryBtn: string;
  signOutConfirmTitle: string;
  signOutConfirmBody: string;
  signOutConfirmYes: string;
  signOutConfirmNo: string;
  newOrderSingle: string;
  newOrderPlural: string;
}

const EN_STRINGS: ChromeStrings = {
  skipToContent: "Skip to main content",
  savedOnPhone: "Saved on phone · will send",
  offlineMode: "Offline · saves on phone",
  onlineReady: "Online",
  tabTalk: "Talk",
  tabPieces: "Pieces",
  tabSales: "Sales",
  tabProfile: "Profile",
  loading: "Loading…",
  retry: "Try again",
  notAvailableYet: "Not available yet.",
  errorGeneric: "Could not load right now.",
  back: "Back",
  close: "Close",
  save: "Save",
  cancel: "Cancel",
  signOut: "Sign out",
  notSetYet: "Not set yet",
  signInTitle: "Sign in",
  signInSubtitle: "Enter your phone number to receive a one-time code.",
  phoneLabel: "Phone number",
  phoneHint: "10-digit mobile number, or with +91 (e.g. +919876543210).",
  sendCode: "Send code",
  sendingCode: "Sending code…",
  otpTitle: "Enter code",
  otpLabel: "Verification code",
  otpHint: "Enter the 6-digit code.",
  verifyCode: "Verify and continue",
  verifyingCode: "Verifying…",
  changePhone: "Change number",
  resendCode: "Resend code",
  demoSignInNotice: "Demo mode: no SMS will be sent.",
  rateLimitedWait: "Too many attempts. Please wait before trying again.",
  chooseLangTitle: "Choose your language",
  chooseLangSubtitle: "Tap a card to hear it. Tap again to choose.",
  tapAgain: "Tap again",
  continueBtn: "Continue",
  sayLanguage: "Say your language",
  listening: "Listening…",
  speakHint: "You can also speak once signed in.",
  talkHeading: "Talk",
  speakLabel: "Speak",
  stopLabel: "Stop",
  holdOrTap: "Tap to speak (up to 25 s)",
  typeLabel: "Type",
  photoLabel: "Photo",
  listenAgain: "Listen again",
  playingAudio: "Playing…",
  sendingTurn: "Sending…",
  typeNoteLabel: "Type a message",
  typePlaceholder: "Write in your language…",
  sendText: "Send",
  emptyTalkPrompt: "Press the mic and tell me about a piece.",
  onboardingPrompt: "Welcome. Press the mic and tell me your name, village, craft, and looms.",
  micUnavailable: "Microphone is not available here. You can type instead.",
  clipTooLarge: "Recording is over 2 MiB. Please keep it a little shorter.",
  repeatPrompt: "Please say that again clearly.",
  retakePrompt: "Please take a clearer photo.",
  typeInsteadPrompt: "Speech was unclear. You can type instead.",
  pendingProposalHeading: "Waiting for your decision",
  changeLanguage: "Language",
  queuedNotice: "Saved on phone · will send when online.",
  youLabel: "You",
  assistantLabel: "Hastakshar",
  haan: "Haan",
  na: "Na",
  haanYaNa: "Haan ya na?",
  waitingAnswer: "Waiting for your answer",
  noPendingProposal: "No pending proposal right now.",
  termsLocked: "These exact terms are locked in. Any change starts a new proposal.",
  costFloor: "Cost floor",
  marketBand: "Market band",
  suggestedPrice: "Suggested price",
  priceLabel: "Price",
  qtyLabel: "Quantity",
  deadlineLabel: "Days",
  noBandAvailable: "No comparable market data yet",
  darpanTitle: "Darpan · photos",
  takePhoto: "Take photo",
  uploadFromDevice: "Choose photo",
  uploadingPhoto: "Uploading…",
  cameraUnavailable: "Camera preview unavailable. Choose a photo file instead.",
  photosLabel: "Photos",
  noPhotosYet: "No photos added yet.",
  onlyWhatsTrue: "Only what's true",
  truthLockVerified: "All claims verified",
  truthLockIncomplete: "Needs evidence before publishing",
  myPiecesTitle: "My pieces",
  newPieceBtn: "New",
  piecesEmpty: "No pieces yet. Press the mic and tell me about one.",
  sectionWaiting: "Waiting for your answer",
  sectionDraft: "In progress",
  sectionApproved: "Approved",
  sectionPublished: "Published",
  sectionSold: "Sold",
  untitledPiece: "Untitled piece",
  pieceNotFound: "Piece not found.",
  backToPieces: "Back to pieces",
  previewStoryCard: "Preview QR story card",
  noClaimsYet: "No verified details yet.",
  noStoryYet: "No story written yet.",
  addPhotos: "Add photos",
  salesTitle: "Sales",
  tabOrders: "Orders",
  tabInquiries: "Bulk inquiries",
  ordersEmpty: "No orders yet.",
  inquiriesEmpty: "No bulk inquiries yet.",
  ordersUnavailable: "Orders are not available yet.",
  inquiriesUnavailable: "Bulk inquiries are not available yet.",
  stepAccepted: "Accepted",
  stepDispatched: "Dispatched",
  stepDelivered: "Delivered",
  acceptOrder: "Accept order",
  markDispatched: "Mark dispatched",
  markDelivered: "Mark delivered",
  buyerLabel: "Buyer",
  saudaLabel: "Saudā · Bulk inquiry",
  requestedLabel: "Requested",
  capacityLabel: "Loom check",
  counterOfferLabel: "Counter-offer",
  orderStatusPending: "Pending acceptance",
  orderStatusAccepted: "Accepted",
  orderStatusDispatched: "Dispatched",
  orderStatusDelivered: "Delivered",
  profileTitle: "Maker profile",
  workshopDetails: "Workshop details",
  loomsLabel: "Workstations / Looms",
  daysPerPieceLabel: "Days per piece",
  fairWageLabel: "Fair wage",
  languageSection: "Language",
  tapToChangeLanguage: "Tap to change language",
  voicePrivacyTitle: "Voice and privacy",
  voicePrivacyBody:
    "Voice notes stay saved on your phone until sent. Nothing is priced, published, or accepted without your spoken Haan.",
  onboardedBadge: "Profile complete",
  onboardingNeededBadge: "Setup not finished",
  onboardingQuestionCount: "Question",
  onboardingQ1: "What is your name?",
  onboardingQ2: "Which village or cluster do you work in?",
  onboardingQ3: "What do you make?",
  onboardingQ4: "How many workstations or looms do you have?",
  onboardingQ5: "How many days for one piece?",
  onboardingQ6: "What is your hourly wage (₹)?",
  numberNeeded: "Please give the answer as a number.",
  youSaidLabel: "You said",
  looksRightNext: "Looks right, next",
  finishOnboarding: "Finish setup",
  skipToTalk: "Go to Talk",
  didNotHearTitle: "Did not hear clearly",
  typeInsteadBtn: "Type instead",
  speakAgain: "Speak again",
  noInternetTitle: "No internet",
  speakMoreHint: "You can keep speaking",
  waitingToSendTitle: "Waiting to send",
  waitingToSendEmpty: "Nothing waiting to send.",
  sendNow: "Send now",
  savedAtLabel: "saved",
  voiceClipLabel: "Voice",
  textNoteShort: "Text",
  answerLabel: "Answer",
  retakePhotoBtn: "Retake photo",
  photoBlurryTitle: "Photo is unclear",
  publishQuestionTitle: "Put in the shop?",
  publishTitle: "Publish",
  setPriceTitle: "Set price",
  bulkOrderTitle: "Bulk order",
  pieceLabel: "Piece",
  publishedTitle: "Now in the shop",
  publishedSubtitle: "Your card has a QR code. Buyers can see your story.",
  sendCardBtn: "Send card",
  saveCardBtn: "Save card",
  homeBtn: "Home",
  cardLinkCopied: "Story link copied.",
  theyAskedLabel: "They asked",
  loomCapacityLabel: "Workshop capacity",
  bulkFloorLabel: "Bulk cost floor",
  suggestedReplyLabel: "Suggested reply",
  startSpeakingBtn: "Start speaking",
  yourPhotoLabel: "Your photo",
  storyLabel: "Story",
  readyLabel: "Ready",
  talkAboutThisBtn: "Talk about this",
  takePhotosBtn: "Take photos",
  photoFullSlot: "Full",
  photoEdgeSlot: "Border",
  photoCloseSlot: "Close-up",
  photoMoreSlot: "Add more",
  orderTitle: "Order",
  orderNotFound: "Order not found.",
  inquiryNotFound: "Bulk inquiry not found.",
  statusLabel: "Status",
  paymentLabel: "Payment",
  acceptQuestion: "Accept this order?",
  noOrdersSubtitle: "Orders will show up here when a buyer orders your work.",
  noInquiriesSubtitle: "Bulk requests from buyers will show up here.",
  canMakeInDaysLabel: "Can make in requested days",
  daysNeededLabel: "Days needed",
  myWorkTitle: "My work",
  myWorkSubtitle: "Craft, workstations, fair wage",
  myStoryCardsTitle: "My story cards",
  helpTitle: "Help",
  nameLabel: "Name",
  villageLabel: "Village",
  craftLabel: "Craft",
  hourlyWageLabel: "Hourly wage (₹)",
  savedSuccess: "Saved.",
  privacyVoiceHeading: "Your voice",
  privacyVoiceBody: "Sent to understand what you say and stored as text.",
  privacyHaanHeading: "Your Haan",
  privacyHaanBody: "Every Haan and Na is recorded. It cannot be erased.",
  privacyBuyersHeading: "What buyers see",
  privacyBuyersBody: "Your name, village, story, and photos. Never your phone number.",
  helpQ1: "How do I add a new piece?",
  helpA1: "Press the mic and tell me about it.",
  helpQ2: "Want to change the price?",
  helpA2: "Say 'Na', then tell me your price.",
  helpQ3: "Will anything sell without asking me?",
  helpA3: "No. Every step happens only after your Haan.",
  cardsEmpty: "No published story cards yet.",
  cardScanHint: "Scanning opens your story",
  openStoryBtn: "Open story",
  signOutConfirmTitle: "Sign out?",
  signOutConfirmBody: "Voice notes saved on this phone that have not been sent will be removed.",
  signOutConfirmYes: "Yes, sign out",
  signOutConfirmNo: "No, keep me in",
  newOrderSingle: "You have 1 new order",
  newOrderPlural: "You have {count} new orders",
};

const HI_STRINGS: ChromeStrings = {
  skipToContent: "मुख्य सामग्री पर जाएँ",
  savedOnPhone: "फ़ोन पर सुरक्षित · भेजेंगे",
  offlineMode: "ऑफ़लाइन · फ़ोन पर सुरक्षित",
  onlineReady: "ऑनलाइन",
  tabTalk: "बोलें",
  tabPieces: "टुकड़े",
  tabSales: "बिक्री",
  tabProfile: "मैं",
  loading: "लोड हो रहा है…",
  retry: "फिर से कोशिश करें",
  notAvailableYet: "यह सुविधा अभी उपलब्ध नहीं है।",
  errorGeneric: "अभी जानकारी नहीं मिल सकी।",
  back: "वापस",
  close: "बंद",
  save: "सहेजें",
  cancel: "रद्द करें",
  signOut: "साइन आउट",
  notSetYet: "अभी तय नहीं",
  signInTitle: "अपना फ़ोन नंबर",
  signInSubtitle: "हम एक कोड भेजेंगे।",
  phoneLabel: "फ़ोन",
  phoneHint: "10 अंकों का मोबाइल नंबर या +91 के साथ लिखें।",
  sendCode: "कोड भेजें",
  sendingCode: "कोड भेजा जा रहा है…",
  otpTitle: "कोड डालें",
  otpLabel: "सत्यापन कोड",
  otpHint: "6 अंकों का कोड डालें।",
  verifyCode: "आगे बढ़ें",
  verifyingCode: "जाँच हो रही है…",
  changePhone: "नंबर बदलें",
  resendCode: "कोड फिर भेजें",
  demoSignInNotice: "डेमो मोड: कोई SMS नहीं जाएगा।",
  rateLimitedWait: "बहुत बार कोशिश हुई। कृपया थोड़ी देर बाद फिर प्रयास करें।",
  chooseLangTitle: "अपनी भाषा चुनें",
  chooseLangSubtitle: "चुनने के लिए भाषा पर टैप करें। आगे बढ़ने के लिए फिर टैप करें।",
  tapAgain: "फिर टैप करें",
  continueBtn: "आगे बढ़ें",
  sayLanguage: "बोलकर चुनें",
  listening: "सुन रहे हैं…",
  speakHint: "साइन इन के बाद आप बोलकर भी बात कर सकते हैं।",
  talkHeading: "बातचीत",
  speakLabel: "बोलें",
  stopLabel: "रोकें",
  holdOrTap: "बोलने के लिए दबाएँ (25 सेकंड तक)",
  typeLabel: "लिखें",
  photoLabel: "फ़ोटो",
  listenAgain: "फिर से सुनें",
  playingAudio: "सुन रहे हैं…",
  sendingTurn: "भेज रहे हैं…",
  typeNoteLabel: "संदेश लिखें",
  typePlaceholder: "अपनी भाषा में लिखें…",
  sendText: "भेजें",
  emptyTalkPrompt: "माइक दबाएँ और अपने टुकड़े के बारे में बताएँ।",
  onboardingPrompt: "स्वागत है। माइक दबाएँ और अपना नाम, गाँव, काम और करघे बताएँ।",
  micUnavailable: "यहाँ माइक उपलब्ध नहीं है। आप लिखकर भेज सकते हैं।",
  clipTooLarge: "आवाज़ 2 MB से बड़ी है। कृपया छोटा संदेश बोलें।",
  repeatPrompt: "कृपया साफ़-साफ़ फिर से बोलें।",
  retakePrompt: "कृपया साफ़ फ़ोटो फिर से लें।",
  typeInsteadPrompt: "आवाज़ साफ़ नहीं मिली। कृपया लिखकर बताएँ।",
  pendingProposalHeading: "आपके जवाब का इंतज़ार",
  changeLanguage: "भाषा",
  queuedNotice: "फ़ोन पर सुरक्षित · नेटवर्क आने पर अपने-आप जाएगा।",
  youLabel: "आप",
  assistantLabel: "हस्ताक्षर",
  haan: "हाँ",
  na: "ना",
  haanSub: "हाँ · yes",
  naSub: "ना · no",
  haanYaNa: "हाँ या ना?",
  waitingAnswer: "आपके जवाब का इंतज़ार",
  noPendingProposal: "अभी कोई लंबित प्रस्ताव नहीं है।",
  termsLocked: "शर्तें इस कोड से जुड़ी हैं। कुछ बदला तो नया प्रस्ताव बनेगा।",
  costFloor: "आपकी लागत (इससे कम नहीं)",
  marketBand: "बाज़ार में इसी तरह के",
  suggestedPrice: "सुझाई कीमत",
  priceLabel: "कीमत",
  qtyLabel: "मात्रा",
  deadlineLabel: "दिन",
  noBandAvailable: "बाज़ार की तुलना अभी उपलब्ध नहीं है",
  darpanTitle: "दर्पण · फ़ोटो",
  takePhoto: "फ़ोटो लें",
  uploadFromDevice: "फ़ोन से फ़ोटो चुनें",
  uploadingPhoto: "फ़ोटो अपलोड हो रही है…",
  cameraUnavailable: "कैमरा उपलब्ध नहीं है। फ़ोन से फ़ोटो चुनें।",
  photosLabel: "फ़ोटो",
  noPhotosYet: "अभी कोई फ़ोटो नहीं जुड़ी है।",
  onlyWhatsTrue: "केवल वही जो सच है",
  truthLockVerified: "सभी तथ्य प्रमाणित हैं",
  truthLockIncomplete: "प्रकाशन से पहले प्रमाण ज़रूरी है",
  myPiecesTitle: "मेरे टुकड़े",
  newPieceBtn: "नया",
  piecesEmpty: "अभी कोई टुकड़ा नहीं है। माइक दबाएँ और किसी टुकड़े के बारे में बताएँ।",
  sectionWaiting: "आपके जवाब का इंतज़ार",
  sectionDraft: "तैयार हो रहे हैं",
  sectionApproved: "मंज़ूर",
  sectionPublished: "बिक्री पर",
  sectionSold: "बिक गए",
  untitledPiece: "बिना नाम का टुकड़ा",
  pieceNotFound: "यह टुकड़ा नहीं मिला।",
  backToPieces: "टुकड़ों पर वापस",
  previewStoryCard: "QR कहानी कार्ड देखें",
  noClaimsYet: "अभी कोई प्रमाणित जानकारी दर्ज नहीं है।",
  noStoryYet: "अभी कहानी तैयार नहीं हुई है।",
  addPhotos: "फ़ोटो जोड़ें",
  salesTitle: "बिक्री",
  tabOrders: "ऑर्डर",
  tabInquiries: "थोक पूछताछ",
  ordersEmpty: "अभी कोई ऑर्डर नहीं है।",
  inquiriesEmpty: "अभी कोई थोक पूछताछ नहीं है।",
  ordersUnavailable: "ऑर्डर की जानकारी अभी उपलब्ध नहीं है।",
  inquiriesUnavailable: "थोक पूछताछ अभी उपलब्ध नहीं है।",
  stepAccepted: "स्वीकार",
  stepDispatched: "भेजा",
  stepDelivered: "पहुँचा",
  acceptOrder: "ऑर्डर स्वीकार करें",
  markDispatched: "भेजा गया लिखें",
  markDelivered: "पहुँच गया लिखें",
  buyerLabel: "ख़रीदार",
  saudaLabel: "सौदा · थोक पूछताछ",
  requestedLabel: "माँग",
  capacityLabel: "क्षमता जाँच",
  counterOfferLabel: "जवाबी प्रस्ताव",
  orderStatusPending: "स्वीकृति बाकी",
  orderStatusAccepted: "स्वीकार हुआ",
  orderStatusDispatched: "भेज दिया",
  orderStatusDelivered: "पहुँच गया",
  profileTitle: "मैं",
  workshopDetails: "कार्यशाला विवरण",
  loomsLabel: "कार्यस्थल / करघे",
  daysPerPieceLabel: "एक चीज़ में दिन",
  fairWageLabel: "घंटे की मज़दूरी",
  languageSection: "भाषा",
  tapToChangeLanguage: "भाषा बदलने के लिए दबाएँ",
  voicePrivacyTitle: "आवाज़ और निजता",
  voicePrivacyBody:
    "आपकी आवाज़ फ़ोन पर सुरक्षित रहती है। आपकी “हाँ” के बिना कोई कीमत, प्रकाशन या सौदा तय नहीं होता।",
  onboardedBadge: "प्रोफ़ाइल पूरी है",
  onboardingNeededBadge: "बोलकर जानकारी देना बाकी है",
  onboardingQuestionCount: "सवाल",
  onboardingQ1: "आपका नाम क्या है?",
  onboardingQ2: "आप किस गाँव या क्लस्टर से हैं?",
  onboardingQ3: "आप क्या बनाते हैं?",
  onboardingQ4: "आपके पास कितने कार्यस्थल या करघे हैं?",
  onboardingQ5: "एक चीज़ बनने में कितने दिन लगते हैं?",
  onboardingQ6: "आपकी प्रति घंटा मज़दूरी (₹) क्या है?",
  numberNeeded: "कृपया जवाब अंकों में दें।",
  youSaidLabel: "आपने कहा",
  looksRightNext: "सही है, आगे",
  finishOnboarding: "पूरा करें",
  skipToTalk: "बोलने पर जाएँ",
  didNotHearTitle: "ठीक से सुनाई नहीं दिया",
  typeInsteadBtn: "लिख कर बताएँ",
  speakAgain: "दोबारा बोलें",
  noInternetTitle: "इंटरनेट नहीं है",
  speakMoreHint: "और बोल सकते हैं",
  waitingToSendTitle: "भेजना बाकी",
  waitingToSendEmpty: "भेजने के लिए कुछ बाकी नहीं है।",
  sendNow: "अभी भेजें",
  savedAtLabel: "सेव है",
  voiceClipLabel: "आवाज़",
  textNoteShort: "लिखा हुआ",
  answerLabel: "जवाब",
  retakePhotoBtn: "दोबारा फ़ोटो लें",
  photoBlurryTitle: "फ़ोटो धुंधली है",
  publishQuestionTitle: "दुकान में डालें?",
  publishTitle: "प्रकाशित करें",
  setPriceTitle: "कीमत तय करें",
  bulkOrderTitle: "बड़ा ऑर्डर",
  pieceLabel: "चीज़",
  publishedTitle: "दुकान में आ गया",
  publishedSubtitle: "कार्ड पर QR है। ख़रीदार आपकी कहानी देख सकता है।",
  sendCardBtn: "कार्ड भेजें",
  saveCardBtn: "कार्ड सेव करें",
  homeBtn: "होम",
  cardLinkCopied: "कहानी का लिंक कॉपी हुआ।",
  theyAskedLabel: "उन्होंने माँगा",
  loomCapacityLabel: "कार्यशाला की क्षमता",
  bulkFloorLabel: "लागत की सीमा",
  suggestedReplyLabel: "जवाब का सुझाव",
  startSpeakingBtn: "बोलना शुरू करें",
  yourPhotoLabel: "आपकी फ़ोटो",
  storyLabel: "कहानी",
  readyLabel: "तैयार",
  talkAboutThisBtn: "इस पर बात करें",
  takePhotosBtn: "फ़ोटो लें",
  photoFullSlot: "पूरी",
  photoEdgeSlot: "किनारा",
  photoCloseSlot: "पास से",
  photoMoreSlot: "और जोड़ें",
  orderTitle: "ऑर्डर",
  orderNotFound: "ऑर्डर नहीं मिला।",
  inquiryNotFound: "थोक पूछताछ नहीं मिली।",
  statusLabel: "हालत",
  paymentLabel: "भुगतान",
  acceptQuestion: "इसे स्वीकार करें?",
  noOrdersSubtitle: "कुछ बिकते ही यहाँ दिखेगा।",
  noInquiriesSubtitle: "थोक पूछताछ आने पर यहाँ दिखेगी।",
  canMakeInDaysLabel: "तय दिनों में बन सकते हैं",
  daysNeededLabel: "पूरे के लिए दिन",
  myWorkTitle: "मेरा काम",
  myWorkSubtitle: "शिल्प, करघे, मज़दूरी",
  myStoryCardsTitle: "मेरे कहानी कार्ड",
  helpTitle: "मदद",
  nameLabel: "नाम",
  villageLabel: "गाँव",
  craftLabel: "शिल्प",
  hourlyWageLabel: "घंटे की मज़दूरी (₹)",
  savedSuccess: "सहेजा गया।",
  privacyVoiceHeading: "आपकी आवाज़",
  privacyVoiceBody: "आपकी बात समझने के लिए भेजी जाती है और लिखे हुए रूप में रखी जाती है।",
  privacyHaanHeading: "आपकी हाँ",
  privacyHaanBody: "हर हाँ और ना का रिकॉर्ड रहता है। उसे मिटाया नहीं जा सकता।",
  privacyBuyersHeading: "ख़रीदार क्या देखता है",
  privacyBuyersBody: "आपका नाम, गाँव, कहानी और फ़ोटो। फ़ोन नंबर नहीं।",
  helpQ1: "नई चीज़ कैसे डालूँ?",
  helpA1: "माइक दबाइए और उसके बारे में बताइए।",
  helpQ2: "कीमत बदलनी है?",
  helpA2: "'ना' कहिए, फिर अपनी कीमत बोलिए।",
  helpQ3: "क्या बिना पूछे कुछ बिकेगा?",
  helpA3: "नहीं। हर काम आपकी हाँ के बाद।",
  cardsEmpty: "अभी कोई कहानी कार्ड प्रकाशित नहीं हुआ है।",
  cardScanHint: "स्कैन करने पर आपकी कहानी खुलेगी",
  openStoryBtn: "कहानी देखें",
  signOutConfirmTitle: "साइन आउट करें?",
  signOutConfirmBody: "फ़ोन में सेव आवाज़ें भेजे बिना हट जाएँगी।",
  signOutConfirmYes: "हाँ, साइन आउट",
  signOutConfirmNo: "नहीं, रहने दें",
  newOrderSingle: "आपका 1 नया ऑर्डर है",
  newOrderPlural: "आपके {count} नए ऑर्डर हैं",
};

const MR_STRINGS: ChromeStrings = {
  skipToContent: "मुख्य मजकुरावर जा",
  savedOnPhone: "फोनवर जतन · पाठवले जाईल",
  offlineMode: "ऑफलाइन · फोनवर जतन",
  onlineReady: "ऑनलाइन",
  tabTalk: "बोला",
  tabPieces: "वस्तू",
  tabSales: "विक्री",
  tabProfile: "मी",
  loading: "लोड होत आहे…",
  retry: "पुन्हा प्रयत्न करा",
  notAvailableYet: "ही सेवा अद्याप उपलब्ध नाही.",
  errorGeneric: "सध्या माहिती मिळू शकली नाही.",
  back: "मागे",
  close: "बंद",
  save: "जतन करा",
  cancel: "रद्द करा",
  signOut: "बाहेर पडा",
  notSetYet: "अद्याप ठरवले नाही",
  signInTitle: "साइन इन करा",
  signInSubtitle: "कोड मिळवण्यासाठी तुमचा फोन नंबर टाका.",
  phoneLabel: "फोन नंबर",
  phoneHint: "१० अंकी मोबाईल नंबर किंवा +91 सह लिहा.",
  sendCode: "कोड पाठवा",
  sendingCode: "कोड पाठवत आहे…",
  otpTitle: "कोड टाका",
  otpLabel: "पडताळणी कोड",
  otpHint: "६ अंकी कोड टाका.",
  verifyCode: "पुढे जा",
  verifyingCode: "तपासत आहे…",
  changePhone: "नंबर बदला",
  resendCode: "कोड पुन्हा पाठवा",
  demoSignInNotice: "डेमो मोड: कोणताही SMS जाणार नाही.",
  rateLimitedWait: "खूप प्रयत्न झाले. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
  chooseLangTitle: "तुमची भाषा निवडा",
  chooseLangSubtitle: "निवडण्यासाठी भाषेवर टॅप करा. पुढे जाण्यासाठी पुन्हा टॅप करा.",
  tapAgain: "पुन्हा टॅप करा",
  continueBtn: "पुढे जा",
  sayLanguage: "बोलून निवडा",
  listening: "ऐकत आहे…",
  speakHint: "साइन इन केल्यानंतर तुम्ही बोलूनही संवाद साधू शकता.",
  talkHeading: "संवाद",
  speakLabel: "बोला",
  stopLabel: "थांबवा",
  holdOrTap: "बोलण्यासाठी दाबा (२५ सेकंदांपर्यंत)",
  typeLabel: "लिहा",
  photoLabel: "फोटो",
  listenAgain: "पुन्हा ऐका",
  playingAudio: "ऐकत आहे…",
  sendingTurn: "पाठवत आहे…",
  typeNoteLabel: "संदेश लिहा",
  typePlaceholder: "तुमच्या भाषेत लिहा…",
  sendText: "पाठवा",
  emptyTalkPrompt: "माइक दाबा आणि तुमच्या वस्तूबद्दल सांगा.",
  onboardingPrompt: "स्वागत आहे. माइक दाबा आणि तुमचे नाव, गाव, कला आणि हातमाग सांगा.",
  micUnavailable: "येथे माइक उपलब्ध नाही. तुम्ही लिहून पाठवू शकता.",
  clipTooLarge: "आवाज २ MB पेक्षा मोठा आहे. कृपया छोटा संदेश बोला.",
  repeatPrompt: "कृपया पुन्हा स्पष्ट बोला.",
  retakePrompt: "कृपया स्पष्ट फोटो पुन्हा घ्या.",
  typeInsteadPrompt: "आवाज स्पष्ट आला नाही. कृपया लिहून सांगा.",
  pendingProposalHeading: "तुमच्या उत्तराची प्रतीक्षा",
  changeLanguage: "भाषा",
  queuedNotice: "फोनवर जतन · नेटवर्क आल्यावर आपोआप पाठवले जाईल.",
  youLabel: "तुम्ही",
  assistantLabel: "हस्ताक्षर",
  haan: "हो",
  na: "नाही",
  haanSub: "हो · yes",
  naSub: "नाही · no",
  haanYaNa: "हो की नाही?",
  waitingAnswer: "तुमच्या उत्तराची प्रतीक्षा",
  noPendingProposal: "सध्या कोणताही प्रलंबित प्रस्ताव नाही.",
  termsLocked: "अटी या कोडशी जोडलेल्या आहेत. बदल झाल्यास नवा प्रस्ताव तयार होईल.",
  costFloor: "तुमचा खर्च (यापेक्षा कमी नाही)",
  marketBand: "बाजारातील अशीच कामे",
  suggestedPrice: "सुचवलेली किंमत",
  priceLabel: "किंमत",
  qtyLabel: "नग",
  deadlineLabel: "दिवस",
  noBandAvailable: "बाजारातील तुलना अद्याप उपलब्ध नाही",
  darpanTitle: "दर्पण · फोटो",
  takePhoto: "फोटो काढा",
  uploadFromDevice: "फोनमधून फोटो निवडा",
  uploadingPhoto: "फोटो अपलोड होत आहे…",
  cameraUnavailable: "कॅमेरा उपलब्ध नाही. फोनमधून फोटो निवडा.",
  photosLabel: "फोटो",
  noPhotosYet: "अद्याप कोणताही फोटो जोडलेला नाही.",
  onlyWhatsTrue: "फक्त जे खरे आहे तेच",
  truthLockVerified: "सर्व माहिती प्रमाणित आहे",
  truthLockIncomplete: "प्रसिद्ध करण्यापूर्वी पुरावा आवश्यक आहे",
  myPiecesTitle: "माझ्या वस्तू",
  newPieceBtn: "नवीन",
  piecesEmpty: "अद्याप कोणतीही वस्तू नाही. माइक दाबा आणि एका वस्तूबद्दल सांगा.",
  sectionWaiting: "तुमच्या उत्तराची प्रतीक्षा",
  sectionDraft: "तयार होत आहेत",
  sectionApproved: "मंजूर",
  sectionPublished: "विक्रीसाठी",
  sectionSold: "विकल्या गेल्या",
  untitledPiece: "नाव नसलेली वस्तू",
  pieceNotFound: "ही वस्तू सापडली नाही.",
  backToPieces: "वस्तूंवर परत",
  previewStoryCard: "QR कथा कार्ड पहा",
  noClaimsYet: "अद्याप कोणतीही प्रमाणित माहिती नोंदलेली नाही.",
  noStoryYet: "अद्याप कथा तयार झालेली नाही.",
  addPhotos: "फोटो जोडा",
  salesTitle: "विक्री",
  tabOrders: "ऑर्डर",
  tabInquiries: "घाऊक चौकशी",
  ordersEmpty: "अद्याप कोणतीही ऑर्डर नाही.",
  inquiriesEmpty: "अद्याप कोणतीही घाऊक चौकशी नाही.",
  ordersUnavailable: "ऑर्डरची माहिती अद्याप उपलब्ध नाही.",
  inquiriesUnavailable: "घाऊक चौकशी अद्याप उपलब्ध नाही.",
  stepAccepted: "स्वीकारले",
  stepDispatched: "पाठवले",
  stepDelivered: "पोहोचले",
  acceptOrder: "ऑर्डर स्वीकारा",
  markDispatched: "पाठवले म्हणून नोंदवा",
  markDelivered: "पोहोचले म्हणून नोंदवा",
  buyerLabel: "खरेदीदार",
  saudaLabel: "सौदा · घाऊक चौकशी",
  requestedLabel: "मागणी",
  capacityLabel: "क्षमता तपासणी",
  counterOfferLabel: "प्रतिप्रस्ताव",
  orderStatusPending: "स्वीकृती बाकी",
  orderStatusAccepted: "स्वीकारले",
  orderStatusDispatched: "पाठवले",
  orderStatusDelivered: "पोहोचले",
  profileTitle: "माझी ओळख",
  workshopDetails: "कार्यशाळा तपशील",
  loomsLabel: "कामाची जागा / हातमाग",
  daysPerPieceLabel: "प्रती वस्तू दिवस",
  fairWageLabel: "योग्य मजुरी",
  languageSection: "भाषा",
  tapToChangeLanguage: "भाषा बदलण्यासाठी दाबा",
  voicePrivacyTitle: "आवाज आणि गोपनीयता",
  voicePrivacyBody:
    "तुमचे आवाज फोनवर सुरक्षित राहतात. तुमच्या “हो” शिवाय कोणतीही किंमत, प्रसिद्धी किंवा व्यवहार ठरवला जात नाही.",
  onboardedBadge: "प्रोफाइल पूर्ण आहे",
  onboardingNeededBadge: "बोलून माहिती देणे बाकी आहे",
  onboardingQuestionCount: "प्रश्न",
  onboardingQ1: "तुमचे नाव काय आहे?",
  onboardingQ2: "तुमचे गाव किंवा क्लस्टर कोणते?",
  onboardingQ3: "तुम्ही काय बनवता?",
  onboardingQ4: "तुमच्याकडे किती कामाच्या जागा किंवा हातमाग आहेत?",
  onboardingQ5: "एका वस्तूला किती दिवस लागतात?",
  onboardingQ6: "तुमची तासाची मजुरी (₹) किती आहे?",
  numberNeeded: "कृपया उत्तर अंकांमध्ये द्या.",
  youSaidLabel: "तुम्ही म्हणालात",
  looksRightNext: "बरोबर आहे, पुढे",
  finishOnboarding: "पूर्ण करा",
  skipToTalk: "बोलण्यावर जा",
  didNotHearTitle: "स्पष्ट ऐकू आले नाही",
  typeInsteadBtn: "लिहून सांगा",
  speakAgain: "पुन्हा बोला",
  noInternetTitle: "इंटरनेट नाही",
  speakMoreHint: "आणखी बोलू शकता",
  waitingToSendTitle: "पाठवणे बाकी",
  waitingToSendEmpty: "पाठवण्यासाठी काही बाकी नाही.",
  sendNow: "आता पाठवा",
  savedAtLabel: "जतन केले",
  voiceClipLabel: "आवाज",
  textNoteShort: "मजकूर",
  answerLabel: "उत्तर",
  retakePhotoBtn: "पुन्हा फोटो काढा",
  photoBlurryTitle: "फोटो अस्पष्ट आहे",
  publishQuestionTitle: "दुकानात ठेवायची का?",
  publishTitle: "प्रसिद्ध करा",
  setPriceTitle: "किंमत ठरवा",
  bulkOrderTitle: "मोठी ऑर्डर",
  pieceLabel: "वस्तू",
  publishedTitle: "दुकानात आले आहे",
  publishedSubtitle: "कार्डवर QR आहे. खरेदीदार तुमची कथा पाहू शकतो.",
  sendCardBtn: "कार्ड पाठवा",
  saveCardBtn: "कार्ड जतन करा",
  homeBtn: "होम",
  cardLinkCopied: "कथेची लिंक कॉपी झाली.",
  theyAskedLabel: "त्यांनी मागितले",
  loomCapacityLabel: "कार्यशाळेची क्षमता",
  bulkFloorLabel: "किमान मर्यादा",
  suggestedReplyLabel: "सुचवलेले उत्तर",
  startSpeakingBtn: "बोलणे सुरू करा",
  yourPhotoLabel: "तुमचा फोटो",
  storyLabel: "कथा",
  readyLabel: "तयार",
  talkAboutThisBtn: "यावर बोला",
  takePhotosBtn: "फोटो काढा",
  photoFullSlot: "पूर्ण",
  photoEdgeSlot: "किनार",
  photoCloseSlot: "जवळून",
  photoMoreSlot: "आणखी जोडा",
  orderTitle: "ऑर्डर",
  orderNotFound: "ऑर्डर सापडली नाही.",
  inquiryNotFound: "घाऊक चौकशी सापडली नाही.",
  statusLabel: "स्थिती",
  paymentLabel: "पेमेंट",
  acceptQuestion: "ही ऑर्डर स्वीकारायची का?",
  noOrdersSubtitle: "खरेदीदारांनी घेतल्यावर ऑर्डर येथे दिसतील.",
  noInquiriesSubtitle: "घाऊक चौकशी आल्यावर येथे दिसेल.",
  canMakeInDaysLabel: "त्या दिवसांत बनू शकतात",
  daysNeededLabel: "लागणारे दिवस",
  myWorkTitle: "माझे काम",
  myWorkSubtitle: "कला, हातमाग, मजुरी",
  myStoryCardsTitle: "माझी कथा कार्ड्स",
  helpTitle: "मदत",
  nameLabel: "नाव",
  villageLabel: "गाव",
  craftLabel: "कला",
  hourlyWageLabel: "तासाची मजुरी (₹)",
  savedSuccess: "जतन झाले.",
  privacyVoiceHeading: "तुमचा आवाज",
  privacyVoiceBody: "तुमचे बोलणे समजण्यासाठी पाठवले जाते आणि लिखित स्वरूपात ठेवले जाते.",
  privacyHaanHeading: "तुमचा होकार",
  privacyHaanBody: "प्रत्येक हो आणि नाही नोंदवले जाते. ते पुसता येत नाही.",
  privacyBuyersHeading: "खरेदीदार काय पाहतात",
  privacyBuyersBody: "तुमचे नाव, गाव, कथा आणि फोटो. फोन नंबर नाही.",
  helpQ1: "नवीन वस्तू कशी टाकावी?",
  helpA1: "माइक दाबा आणि त्याबद्दल सांगा.",
  helpQ2: "किंमत बदलायची आहे?",
  helpA2: "'नाही' म्हणा, मग तुमची किंमत सांगा.",
  helpQ3: "विचारल्याशिवाय काही विकले जाईल का?",
  helpA3: "नाही. प्रत्येक काम तुमच्या होकारानंतरच.",
  cardsEmpty: "अद्याप कोणतेही कथा कार्ड प्रसिद्ध झालेले नाही.",
  cardScanHint: "स्कॅन केल्यावर तुमची कथा उघडेल",
  openStoryBtn: "कथा पहा",
  signOutConfirmTitle: "बाहेर पडायचे का?",
  signOutConfirmBody: "फोनवर जतन केलेले आवाज न पाठवता काढले जातील.",
  signOutConfirmYes: "हो, बाहेर पडा",
  signOutConfirmNo: "नाही, राहू द्या",
  newOrderSingle: "तुमची 1 नवीन ऑर्डर आहे",
  newOrderPlural: "तुमच्या {count} नवीन ऑर्डर आहेत",
};

const TABLES: Record<SupportedLocale, ChromeStrings> = {
  "en-IN": EN_STRINGS,
  "hi-IN": HI_STRINGS,
  "mr-IN": MR_STRINGS,
  "ta-IN": TA_STRINGS,
  "bn-IN": BN_STRINGS,
  "te-IN": TE_STRINGS,
  "gu-IN": GU_STRINGS,
};

export function normalizeLocale(locale?: string | null): SupportedLocale {
  if (!locale) return "en-IN";
  const lower = locale.toLowerCase();
  if (lower.startsWith("hi")) return "hi-IN";
  if (lower.startsWith("mr")) return "mr-IN";
  if (lower.startsWith("ta")) return "ta-IN";
  if (lower.startsWith("bn")) return "bn-IN";
  if (lower.startsWith("te")) return "te-IN";
  if (lower.startsWith("gu")) return "gu-IN";
  return "en-IN";
}

export function getChromeStrings(locale?: string | null): ChromeStrings {
  return TABLES[normalizeLocale(locale)];
}

export function toHtmlLang(locale?: string | null): string {
  const normalized = normalizeLocale(locale);
  const found = ALL_LANGUAGE_OPTIONS.find((item) => item.code === normalized);
  return found ? found.htmlLang : "en";
}

export function getLanguageOption(locale?: string | null): LanguageOption {
  const normalized = normalizeLocale(locale);
  return (
    ALL_LANGUAGE_OPTIONS.find((item) => item.code === normalized) ?? ENGLISH_OPTION
  );
}

export function getStoredLocale(): SupportedLocale | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (!raw) return null;
    return normalizeLocale(raw);
  } catch {
    return null;
  }
}

export function setStoredLocale(locale: SupportedLocale): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Ignore storage quota / privacy mode failures.
  }
}

export function clearStoredLocale(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(LOCALE_STORAGE_KEY);
  } catch {
    // Ignore storage failures.
  }
}

export function formatNewOrderNotice(strings: ChromeStrings, count: number): string {
  if (count === 1) return strings.newOrderSingle;
  return strings.newOrderPlural.replace("{count}", String(count));
}

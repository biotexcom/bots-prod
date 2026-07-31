// webapp/src/i18n.js
// @ts-check

const tg = globalThis.Telegram?.WebApp;

/** @returns {"ru" | "uz"} */
function detectLang() {
  const code = tg?.initDataUnsafe?.user?.language_code ?? "ru";
  return code === "uz" ? "uz" : "ru";
}

/** @type {"ru" | "uz"} */
let currentLang = "ru";

/** Initialize language from Telegram SDK. Call after tg.ready(). */
export function initLang() {
  currentLang = detectLang();
}

/** @returns {"ru" | "uz"} */
export function getLang() {
  return currentLang;
}

/**
 * Return text for current language.
 * @param {string} ru
 * @param {string} uz
 * @returns {string}
 */
export function t(ru, uz) {
  return currentLang === "uz" ? uz : ru;
}

/** Field labels. */
export const LABELS = {
  name: { ru: "Имя", uz: "Ism" },
  city: { ru: "Область", uz: "Viloyat" },
  age: { ru: "Возраст", uz: "Yosh" },
  height: { ru: "Рост", uz: "Bo'y" },
  weight: { ru: "Вес", uz: "Vazn" },
  children_count: { ru: "Детей", uz: "Bolalar" },
  cesarean_count: { ru: "Кесарево", uz: "Kesarevo" },
  blood_type: { ru: "Группа крови", uz: "Qon guruhi" },
};

/** City options — Russian (stored in DB). */
export const CITIES_RU = [
  "Ташкент",
  "Андижанская",
  "Бухарская",
  "Джизакская",
  "Кашкадарьинская",
  "Навоийская",
  "Наманганская",
  "Самаркандская",
  "Сурхандарьинская",
  "Сырдарьинская",
  "Ташкентская",
  "Ферганская",
  "Хорезмская",
  "Каракалпакстан",
];

/** City options — Uzbek (display). */
export const CITIES_UZ = [
  "Toshkent",
  "Andijon",
  "Buxoro",
  "Jizzax",
  "Qashqadaryo",
  "Navoiy",
  "Namangan",
  "Samarqand",
  "Surxondaryo",
  "Sirdaryo",
  "Toshkent v.",
  "Farg'ona",
  "Xorazm",
  "Qoraqalpog'iston",
];

/** Blood type options (same in both languages except last). */
export const BLOOD_TYPES = ["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-", "Не знаю"];

/** Blood type display for Uzbek. */
export const BLOOD_TYPE_DISPLAY_UZ = { "Не знаю": "Bilmayman" };

/** Validation error messages (used in W2, defined here for completeness). */
export const ERRORS = {
  name_too_short: { ru: "Минимум 3 символа", uz: "Kamida 3 belgi" },
  name_too_long: { ru: "Максимум 100 символов", uz: "Ko'pi bilan 100 belgi" },
  name_forbidden_chars: { ru: "Только буквы", uz: "Faqat harflar" },
  name_mixed_alphabets: { ru: "Не смешивайте алфавиты", uz: "Alifbolarni aralashtirmang" },
  name_too_many_words: { ru: "Максимум 3 слова", uz: "Ko'pi bilan 3 so'z" },
  age_range: { ru: "От 0 до 100", uz: "0 dan 100 gacha" },
  height_range: { ru: "От 0 до 250", uz: "0 dan 250 gacha" },
  weight_range: { ru: "От 0 до 200", uz: "0 dan 200 gacha" },
  not_integer: { ru: "Введите число", uz: "Raqam kiriting" },
  name_required: { ru: "Введите имя", uz: "Ismni kiriting" },
  phone_required_create: { ru: "Добавьте хотя бы один номер", uz: "Kamida bitta raqam qo'shing" },
};

/** Phone validation error messages. */
export const PHONE_ERRORS = {
  phone_required: { ru: "Введите номер", uz: "Raqamni kiriting" },
  phone_digits_only: { ru: "Только цифры", uz: "Faqat raqamlar" },
  phone_wrong_length: { ru: "Неверная длина номера", uz: "Raqam uzunligi noto'g'ri" },
  username_invalid_chars: { ru: "Только буквы, цифры и _", uz: "Faqat harflar, raqamlar va _" },
  username_too_short: { ru: "Минимум 5 символов", uz: "Kamida 5 belgi" },
  username_too_long: { ru: "Максимум 32 символа", uz: "Ko'pi bilan 32 belgi" },
  // Server-side validation codes (returned as the 422 detail by PUT /form).
  too_many_phones: { ru: "Не более 10 номеров", uz: "10 tadan ko'p bo'lmasin" },
  exactly_one_primary: {
    ru: "Нужен ровно один основной номер",
    uz: "Aniq bitta asosiy raqam kerak",
  },
  invalid_phone: { ru: "Неверный номер", uz: "Raqam noto'g'ri" },
  unsupported_country: {
    ru: "Этот код страны не поддерживается",
    uz: "Bu davlat kodi qo'llab-quvvatlanmaydi",
  },
};

/**
 * Why the SAVE refused to adopt an existing card (HTTP 409 `detail` code).
 * The server sends a code, never prose — the wording lives here.
 */
export const SAVE_REFUSALS = {
  two_cards: {
    ru: "⚠️ Номера ведут на две разные анкеты. Передал разработчику — он разберётся",
    uz: "⚠️ Raqamlar ikki xil anketaga olib boradi. Dasturchiga yubordim — u hal qiladi",
  },
  taken: {
    ru: "⚠️ Закреплён за другим менеджером",
    uz: "⚠️ Boshqa menejerga biriktirilgan",
  },
  call_in_progress: {
    ru: "📞 Ей сейчас звонят — попробуй через пару минут",
    uz: "📞 Unga hozir qo'ng'iroq qilishyapti — bir necha daqiqadan keyin urinib ko'ring",
  },
  in_program: { ru: "✅ Она уже в программе", uz: "✅ U allaqachon dasturda" },
};

/** Country codes for phone dropdown. */
export const COUNTRY_CODES = [
  { code: "UZ", dial: "+998", flag: "🇺🇿", name: { ru: "Узбекистан", uz: "O'zbekiston" } },
  { code: "KZ", dial: "+7", flag: "🇰🇿", name: { ru: "Казахстан", uz: "Qozog'iston" } },
  { code: "UA", dial: "+380", flag: "🇺🇦", name: { ru: "Украина", uz: "Ukraina" } },
  { code: "MD", dial: "+373", flag: "🇲🇩", name: { ru: "Молдова", uz: "Moldova" } },
  { code: "RU", dial: "+7", flag: "🇷🇺", name: { ru: "Россия", uz: "Rossiya" } },
  { code: "TR", dial: "+90", flag: "🇹🇷", name: { ru: "Турция", uz: "Turkiya" } },
  { code: "KG", dial: "+996", flag: "🇰🇬", name: { ru: "Кыргызстан", uz: "Qirg'iziston" } },
  { code: "GE", dial: "+995", flag: "🇬🇪", name: { ru: "Грузия", uz: "Gruziya" } },
];

/** Screen-level texts (W3). */
export const TEXTS = {
  main_button: { ru: "Обновить", uz: "Yangilash" },
  load_error: {
    ru: "Не удалось загрузить, попробуйте ещё раз",
    uz: "Yuklab bo'lmadi, qayta urinib ko'ring",
  },
  retry: { ru: "Повторить", uz: "Qayta urinish" },
  save_error: {
    ru: "Не удалось сохранить, попробуйте ещё раз",
    uz: "Saqlab bo'lmadi, qayta urinib ko'ring",
  },
  success: { ru: "Сохранено", uz: "Saqlandi" },
  create_button: { ru: "Добавить анкету", uz: "Anketa qo'shish" },
};

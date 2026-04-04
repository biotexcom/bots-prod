// webapp/src/mock.js
// @ts-check

/**
 * Mock contact data for W1 visual development.
 * Matches FormResponse schema from call_bot/api/routes/webapp/schemas.py.
 */
export const MOCK_CONTACT = {
  name: "Мухаббатхон Абдурахманова",
  city: "Ташкент",
  age: 28,
  height: 165,
  weight: 55,
  children_count: 2,
  cesarean_count: 0,
  blood_type: "II+",
  phones: [
    {
      id: 1,
      phone: "+998901234567",
      country_code: "UZ",
      is_primary: true,
      has_telegram: true,
      telegram_username: "muhabbatxon",
      has_whatsapp: true,
    },
    {
      id: 2,
      phone: "+998917654321",
      country_code: "UZ",
      is_primary: false,
      has_telegram: false,
      telegram_username: null,
      has_whatsapp: true,
    },
  ],
};

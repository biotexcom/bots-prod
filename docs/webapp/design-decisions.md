# Webapp Design Decisions

Осознанные отклонения от скиллов и iOS spec. Эти решения приняты владельцем продукта и **не подлежат "исправлению"** при аудитах.

## Шрифт
- **Inter первым** в font-family (`"Inter", system-ui, ...`). На iOS загрузится Inter вместо SF Pro — это осознанный выбор, Inter нравится больше.
- **font-feature-settings удалён** (cv01-cv04 были Inter-специфичные, убраны при аудите W6).

## Разделители (separators)
- **opacity 0.12** вместо iOS native 0.29. Стандартные разделители слишком тёмные — сделали светлее.

## Поля ввода (inputs)
- **text-align: left** вместо iOS Settings right-aligned. Выбрано по образцу iOS Contacts (скриншот с iPhone) — текст вводится слева после лейбла.
- **Placeholder "необязательно"** с opacity 1, не em dash "—" с opacity 0.5. Пользователю понятнее слово чем прочерк.
- **Label фиксированной ширины 115px** в input-cells (iOS Contacts стиль).

## Шеврон (chevron)
- **14x20px** вместо spec 7x12. Пробовали 10x16, 16x22 — остановились на 14x20. Heroicons SVG path с stroke-width 2.5.

## Иконки полей
- **SVG 20px** внутри квадрата (CSS override) вместо spec 18px. Крупнее — лучше видно.
- **Phosphor Fill** paths (256x256 viewBox) для всех полей. Белая заливка на цветном фоне.

## Тогл (toggle)
- **Без squeeze effect** — кнобка всегда круглая, не растягивается при нажатии. Squeeze выглядел как баг.
- **Клик только на тогл** — текст лейбла не переключает (div wrapper вместо label).

## Dimming overlay
- **Убран** при push/pop анимации. На десктопе выглядел как артефакт ("колхозно"). Parallax -30% достаточно для ощущения глубины.

## Бейджи T/W
- **Standalone SVG иконки** 18px (Telegram синий, WhatsApp зелёный) без квадратного фона. Не стандартные ios-badge pills.

## Desktop adaptation
- **16px** шрифт на десктопе (не 15px) — предотвращает iOS auto-zoom на iPad с клавиатурой.
- **Все desktop overrides** через `@media (hover: hover) and (min-width: 431px)`.

## Телефоны
- **Формат по стране**: `90 123-45-67` (UZ), `999 123-45-67` (RU). Input mask при вводе.
- **Без флагов-emoji** в списке телефонов. Круглые SVG флаги только в phone-edit и country picker.
- **Звёздочка primary** — Phosphor Fill SVG gold (#FFD60A), не emoji.

## Кнопки действий (phone-edit)
- **Всегда видны** в edit mode (Make Primary + Delete), disabled по состоянию.
- **Отдельные карточки** (ios-section) для каждой кнопки, текст по центру.
- **Delete** — tg.showConfirm на iOS, native confirm() на localhost.

## Username поле
- **@ prefix** фиксированный + placeholder "имя_пользователя". Без лейбла "Username".
- **Значение сохраняется** при toggle off/on (не очищается).

// @ts-check

/**
 * Create phone badges (star, Telegram, WhatsApp) container.
 * @param {{ is_primary: boolean, has_telegram: boolean, has_whatsapp: boolean }} phone
 * @returns {HTMLElement | null}
 */
export function createPhoneBadges(phone) {
  const badgesContainer = document.createElement("span");
  badgesContainer.className = "ios-badges";

  if (phone.is_primary) {
    const starSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    starSvg.setAttribute("width", "18");
    starSvg.setAttribute("height", "18");
    starSvg.setAttribute("viewBox", "0 0 256 256");
    starSvg.setAttribute("aria-hidden", "true");
    starSvg.setAttribute("fill", "#FFD60A");
    const starPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
    starPath.setAttribute(
      "d",
      "M234.29,114.85l-45,38.83L203,211.75a16.4,16.4,0,0,1-24.5,17.82L128,198.49,77.47,229.57A16.4,16.4,0,0,1,53,211.75l13.76-58.07-45-38.83A16.46,16.46,0,0,1,31.08,86l59-4.76,22.76-55.08a16.36,16.36,0,0,1,30.27,0l22.75,55.08,59,4.76a16.46,16.46,0,0,1,9.37,28.86Z",
    );
    starSvg.appendChild(starPath);
    badgesContainer.appendChild(starSvg);
  }

  if (phone.has_telegram) {
    const tSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    tSvg.setAttribute("width", "18");
    tSvg.setAttribute("height", "18");
    tSvg.setAttribute("viewBox", "0 0 256 256");
    tSvg.setAttribute("fill", "#2AABEE");
    const tPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
    tPath.setAttribute(
      "d",
      "M228.88,26.19a9,9,0,0,0-9.16-1.57L17.06,103.93a14.22,14.22,0,0,0,2.43,27.21L72,141.45V200a15.92,15.92,0,0,0,10,14.83,15.91,15.91,0,0,0,17.51-3.73l25.32-26.26L165,220a15.88,15.88,0,0,0,10.51,4,16.3,16.3,0,0,0,5-.79,15.85,15.85,0,0,0,10.67-11.63L231.77,35A9,9,0,0,0,228.88,26.19ZM175.53,208,92.85,135.5l119-85.29Z",
    );
    tSvg.appendChild(tPath);
    badgesContainer.appendChild(tSvg);
  }

  if (phone.has_whatsapp) {
    const wSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    wSvg.setAttribute("width", "18");
    wSvg.setAttribute("height", "18");
    wSvg.setAttribute("viewBox", "0 0 24 24");
    wSvg.setAttribute("fill", "#25D366");
    const wPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
    wPath.setAttribute(
      "d",
      "M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z",
    );
    wSvg.appendChild(wPath);
    badgesContainer.appendChild(wSvg);
  }

  return badgesContainer.children.length > 0 ? badgesContainer : null;
}

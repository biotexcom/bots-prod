# The iOS search bar

## Contents

- [8. Search Bar](#8-search-bar)

## 8. Search Bar

Rounded rect with magnifying glass icon, cancel button on focus.

```html
<div class="ios-search">
  <div class="ios-search__field">
    <svg class="ios-search__icon" width="16" height="16" viewBox="0 0 24 24"
         fill="none" stroke="currentColor" stroke-width="2.5"
         stroke-linecap="round" stroke-linejoin="round">
      <circle cx="11" cy="11" r="8"/>
      <line x1="21" y1="21" x2="16.65" y2="16.65"/>
    </svg>
    <input class="ios-search__input" type="search" placeholder="Search"
           enterkeyhint="search">
  </div>
  <button class="ios-search__cancel" type="button">Cancel</button>
</div>
```

```css
.ios-search {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px var(--ios-section-inset);
}

.ios-search__field {
  flex: 1;
  display: flex;
  align-items: center;
  height: var(--ios-search-height);
  background: var(--ios-search-bg);
  border-radius: var(--ios-search-radius);
  padding: 0 8px;
}

.ios-search__icon {
  color: var(--ios-text-tertiary);
  flex-shrink: 0;
  margin-right: 4px;
}

.ios-search__input {
  flex: 1;
  border: none;
  background: none;
  outline: none;
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  color: var(--ios-text-primary);
  padding: 0;
  -webkit-appearance: none;
}

.ios-search__input::placeholder {
  color: var(--ios-text-tertiary);
}

/* Remove Safari search decoration */
.ios-search__input::-webkit-search-cancel-button,
.ios-search__input::-webkit-search-decoration {
  -webkit-appearance: none;
}

.ios-search__cancel {
  background: none;
  border: none;
  color: var(--ios-tint);
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  padding: 0;
  cursor: pointer;
  white-space: nowrap;
  /* Hidden by default, slides in on focus */
  max-width: 0;
  opacity: 0;
  overflow: hidden;
  transition: max-width 250ms ease, opacity 250ms ease;
}

.ios-search--focused .ios-search__cancel {
  max-width: 80px;
  opacity: 1;
}
```

Search JS:

```javascript
function initSearch(searchEl) {
  const input = searchEl.querySelector(".ios-search__input");
  const cancel = searchEl.querySelector(".ios-search__cancel");

  input.addEventListener("focus", () => searchEl.classList.add("ios-search--focused"));

  cancel.addEventListener("click", () => {
    input.value = "";
    input.blur();
    searchEl.classList.remove("ios-search--focused");
    input.dispatchEvent(new Event("input")); // trigger filter reset
  });

  input.addEventListener("blur", () => {
    if (!input.value) {
      searchEl.classList.remove("ios-search--focused");
    }
  });
}
```

---

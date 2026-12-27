// Shared 24 × 24 artwork, encoded once in the stylesheet at build time.
export const icons = {
  info: '<circle cx="12" cy="12" r="9.6"/><path d="M12 10.8v6M12 7.2v.24"/>',
  paper: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h7"/>',
  github:
    '<path fill="currentColor" stroke="none" d="M12 .3a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2c-3.3.7-4-1.6-4-1.6-.6-1.4-1.4-1.8-1.4-1.8-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 0-.8.4-1.3.7-1.6-2.7-.3-5.5-1.3-5.5-5.9 0-1.3.5-2.4 1.2-3.2 0-.3-.5-1.5.2-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0C17.3 4.7 18.3 5 18.3 5c.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.5.4.9 1.1.9 2.2v3.3c0 .3.1.7.8.6A12 12 0 0 0 12 .3"/>',
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5"/>',
  project:
    '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3"/>',
  data: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
  weights: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  pin: '<path d="M9 3h6l-1 6 3 3H7l3-3zM12 12v9"/>',
  benchmark: '<path d="M3 3v18h18M8 16v-5m5 5V5m5 11V8"/>',
  megaphone: '<path d="M3 8h5l12-5v16L8 14H3zM8 8v6m-3 0 2 7h4l-2-6.5"/>',
  diamond: '<path fill="currentColor" stroke="none" d="M12 1 23 12 12 23 1 12Z M12 5Q11 11 5 12Q11 13 12 19Q13 13 19 12Q13 11 12 5" fill-rule="evenodd"/>',
  medal: '<path d="m5 3 4 7m10-7-4 7M9 3l3 5 3-5"/><circle cx="12" cy="15" r="6.5"/><path d="m12 13 1.5 2-1.5 2-1.5-2Z" fill="currentColor"/>',
  laurel: '<path d="M11 21Q1 17 5 6m8 15q10-4 6-15"/><path fill="currentColor" stroke="none" d="M5 9Q3 4 9 2Q9 7 5 9M4 13Q-1 12 0 7Q4 8 4 13M5 14Q4 9 10 8Q10 12 5 14M7 18Q1 19 1 14Q5 14 7 18M9 19Q5 16 10 13Q12 16 9 19M19 9Q21 4 15 2Q15 7 19 9M20 13Q25 12 24 7Q20 8 20 13M19 14Q20 9 14 8Q14 12 19 14M17 18Q23 19 23 14Q19 14 17 18M15 19Q19 16 14 13Q12 16 15 19"/>',
  trophy: '<path d="M6 6H2q0 6 6 6m10-6h4q0 6-6 6m-4 3v5m-5 1h10"/><path fill="currentColor" stroke="none" fill-rule="evenodd" d="M5.5 2h13q0 14-6.5 14T5.5 2ZM12 4l1 3 3 1-3 1-1 3-1-3-3-1 3-1Z"/>',
  orbit: '<path fill="currentColor" d="M12 3q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9Z"/><path d="M7 10C-4 20 4 22 15 15S24 1 15 7"/>',
  spark:
    '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h1"/>',
  agent: '<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 3v4M9 12h.01M15 12h.01M9 16h6"/>',
  hf: '<g stroke="none"><circle cx="12" cy="10.6" r="8.6" fill="#FFD21E"/><ellipse cx="8.9" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><ellipse cx="15.1" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><path d="M7.6 11.6c.9 2.6 2.6 3.9 4.4 3.9s3.5-1.3 4.4-3.9c-1.4.6-2.9.9-4.4.9s-3-.3-4.4-.9Z" fill="#3A3B45"/><path d="M10.3 14.6c.5.6 1.1.9 1.7.9s1.2-.3 1.7-.9c-.5-.5-1.1-.7-1.7-.7s-1.2.2-1.7.7Z" fill="#FF323D"/><ellipse cx="5.2" cy="17.4" rx="2.9" ry="2.1" transform="rotate(-28 5.2 17.4)" fill="#FF9D0B"/><ellipse cx="18.8" cy="17.4" rx="2.9" ry="2.1" transform="rotate(28 18.8 17.4)" fill="#FF9D0B"/></g>',
  compare: '<path d="m16 3 4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16"/>',
  selected: '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="m8 12.5 3 3 5.5-6"/>',
  cite: '<path fill="currentColor" stroke="none" d="M4.5 18.5c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Zm10 0c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Z"/>',
};

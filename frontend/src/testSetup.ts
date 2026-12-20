/** jsdom has no layout, so a test says itself whether the screen is wide. It is by default. */
export function screenIsWide(wide: boolean) {
  window.matchMedia = (media) =>
    Object.assign(new EventTarget(), { matches: wide, media }) as never;
}

screenIsWide(true);

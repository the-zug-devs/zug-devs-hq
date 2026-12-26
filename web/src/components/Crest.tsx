interface CrestProps {
  className?: string;
}

/**
 * The Zug Devs crest (Martin's logo): gold line art, transparent.
 * Theme-aware tint swap — deep antique gold on parchment in light
 * mode, light brass on the verdigris ground in dark mode.
 */
export default function Crest({ className = "h-11 w-auto" }: CrestProps) {
  return (
    <>
      <img
        src="/crest-light.svg"
        alt=""
        aria-hidden
        className={`${className} dark:hidden`}
      />
      <img
        src="/crest-dark.svg"
        alt=""
        aria-hidden
        className={`${className} hidden dark:block`}
      />
    </>
  );
}

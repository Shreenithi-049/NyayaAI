export default function KanoonAttribution() {
  return <picture className="block mb-3">
    <source media="(max-width: 640px)" srcSet="/ikanoon_mobile_powered_transparent.png" />
    <img src="/ikanoon6_powered_transparent.png" alt="Powered by Indian Kanoon" className="max-w-none" />
  </picture>;
}

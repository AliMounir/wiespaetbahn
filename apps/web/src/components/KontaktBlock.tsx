import { kontakt } from "@/lib/legal";
import { Notice } from "./ui";

export async function KontaktBlock() {
  const k = await kontakt();
  if (!k) {
    return (
      <Notice tone="warn">
        <p>
          Die Kontaktangaben sind noch nicht hinterlegt (Umgebungsvariablen IMPRESSUM_NAME, IMPRESSUM_ANSCHRIFT,
          IMPRESSUM_EMAIL).
        </p>
      </Notice>
    );
  }
  return (
    <address className="not-italic leading-relaxed">
      {k.name}
      {k.anschrift.map((z) => (
        <span key={z} className="block">
          {z}
        </span>
      ))}
      <span className="block">
        E-Mail: <a href={`mailto:${k.email}`} className="underline underline-offset-2">{k.email}</a>
      </span>
    </address>
  );
}

import { useParams, useSearchParams } from "react-router-dom";
import MultilingualDocumentReader from "../components/MultilingualDocumentReader";

export default function DocumentReaderPage() {
  const [params] = useSearchParams();
  const { id } = useParams();
  return (
    <main className="card mx-auto max-w-5xl p-5 sm:p-8">
      <MultilingualDocumentReader key={id} id={id} examine={params.get("examine") === "1"} standalone preferTranslated />
    </main>
  );
}

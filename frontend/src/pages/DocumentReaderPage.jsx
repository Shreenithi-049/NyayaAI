import { useLocation, useParams, useSearchParams } from "react-router-dom";
import MultilingualDocumentReader from "../components/MultilingualDocumentReader";
import { useAuth } from "../hooks/useAuth";

export default function DocumentReaderPage() {
  const [params] = useSearchParams();
  const { id } = useParams();
  const { state } = useLocation();
  const { user } = useAuth();
  const textAttribution = user?.role === "LAWYER" || state?.fromCitizenResearch;
  return (
    <main className="card mx-auto max-w-5xl p-5 sm:p-8">
      <MultilingualDocumentReader key={id} id={id} textAttribution={textAttribution} examine={params.get("examine") === "1"} standalone preferTranslated />
    </main>
  );
}

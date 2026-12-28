import { useEffect, useState } from "react";
import axios from "axios";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { useTranslation } from "react-i18next";
import { API, consumeAuthResponse } from "../api";
import { useAuth } from "../auth";

export default function GoogleSignIn({ acceptedTerms = true, referralCode = "" }) {
  const { t } = useTranslation();
  const { setUser } = useAuth();
  const navigate = useNavigate();
  const [clientId, setClientId] = useState("");

  useEffect(() => {
    axios.get(`${API}/auth/config`)
      .then((res) => setClientId(res.data.google_client_id || ""))
      .catch(() => setClientId(""));
  }, []);

  useEffect(() => {
    if (!clientId) return undefined;
    const handleCredential = async (response) => {
      try {
        const result = await axios.post(`${API}/auth/google`, {
          credential: response.credential,
          referral_code: referralCode || undefined,
          accepted_terms: acceptedTerms,
        });
        setUser(consumeAuthResponse(result.data));
        navigate("/dashboard");
      } catch (error) {
        const detail = error.response?.data?.detail;
        toast.error(typeof detail === "string" ? detail : t("auth.googleFailed"));
      }
    };

    const render = () => {
      if (!window.google?.accounts?.id) return;
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: handleCredential,
      });
      const target = document.getElementById("google-signin-btn");
      if (target) {
        target.innerHTML = "";
        window.google.accounts.id.renderButton(target, { theme: "outline", size: "large", width: 320 });
      }
    };

    if (window.google?.accounts?.id) {
      render();
      return undefined;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = render;
    document.body.appendChild(script);
    return undefined;
  }, [clientId, acceptedTerms, referralCode, navigate, setUser, t]);

  if (!clientId) return null;
  return <div id="google-signin-btn" className="flex justify-center mt-4" data-testid="google-signin" />;
}

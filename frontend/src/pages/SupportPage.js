import { useEffect, useState } from "react";
import axios from "axios";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { API } from "../api";

export default function SupportPage({ Shell }) {
  const { t } = useTranslation();
  const [tickets, setTickets] = useState([]);
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [reply, setReply] = useState({});

  const load = () => {
    axios.get(`${API}/support/tickets`).then((res) => setTickets(res.data)).catch(() => setTickets([]));
  };

  useEffect(() => { load(); }, []);

  const createTicket = async (e) => {
    e.preventDefault();
    try {
      await axios.post(`${API}/support/tickets`, { subject, message });
      setSubject("");
      setMessage("");
      toast.success(t("common.success"));
      load();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  const sendReply = async (ticketId) => {
    try {
      await axios.post(`${API}/support/tickets/${ticketId}/reply`, { message: reply[ticketId] || "" });
      setReply({ ...reply, [ticketId]: "" });
      load();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  return (
    <Shell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="support-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("support.title")}</h1>
        <form onSubmit={createTicket} className="card-kawaii p-5 bg-white space-y-3 mb-8">
          <input value={subject} onChange={(e) => setSubject(e.target.value)} className="w-full input-kawaii" placeholder={t("support.subject")} required />
          <textarea value={message} onChange={(e) => setMessage(e.target.value)} className="w-full input-kawaii min-h-[100px] py-3" placeholder={t("support.message")} required />
          <button type="submit" className="px-5 py-2 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold">{t("support.send")}</button>
        </form>
        <div className="space-y-4">
          {tickets.map((ticket) => (
            <div key={ticket.ticket_id} className="card-kawaii p-4 bg-white">
              <h2 className="font-bold mb-2">{ticket.subject}</h2>
              {ticket.messages.map((item, index) => (
                <p key={index} className="text-sm mb-1"><strong>{item.from}:</strong> {item.text}</p>
              ))}
              <div className="flex gap-2 mt-3">
                <input value={reply[ticket.ticket_id] || ""} onChange={(e) => setReply({ ...reply, [ticket.ticket_id]: e.target.value })} className="flex-1 input-kawaii" />
                <button type="button" onClick={() => sendReply(ticket.ticket_id)} className="px-3 py-2 border-2 border-black rounded-xl">{t("support.reply")}</button>
              </div>
            </div>
          ))}
        </div>
      </main>
    </Shell>
  );
}

"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Image from "next/image";
import {
  ShieldCheck,
  ShieldAlert,
  User,
  Award,
  Calendar,
  Building2,
  Fingerprint,
  CircleSlash,
  BadgeCheck,
  Copy,
  Check,
} from "lucide-react";
import { startAuthentication } from "@simplewebauthn/browser";
import {
  verifyCertificate,
  qrUrl,
  holderLoginOptions,
  holderLoginVerify,
  authMe,
  type VerificationResult,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Brand } from "@/components/Brand";
import { useAuth } from "@/lib/auth-context";

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ok"; data: VerificationResult };

export default function VerifyPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const certificateId = decodeURIComponent(params.id as string);
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    verifyCertificate(certificateId)
      .then((data) => setState({ kind: "ok", data }))
      .catch((e) => setState({ kind: "error", message: String(e.message || e) }));
  }, [certificateId]);

  return (
    <div className="min-h-screen oxi-bg-surface flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-6 flex flex-col items-center gap-2">
          <Brand height={24} />
        </div>

        {state.kind === "loading" && (
          <div className="rounded-xl border oxi-border-outline oxi-bg-raised p-8 text-center oxi-text-on-variant">
            Verifying certificate…
          </div>
        )}

        {state.kind === "error" && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-8 text-center">
            <ShieldAlert className="mx-auto mb-3 h-10 w-10 text-red-500" />
            <p className="font-semibold text-red-700">Certificate not found</p>
            <p className="text-sm text-red-600 mt-1">{state.message}</p>
          </div>
        )}

        {state.kind === "ok" && <ResultView data={state.data} />}
      </div>
    </div>
  );
}

function ResultView({ data }: { data: VerificationResult }) {
  const [showHolder, setShowHolder] = useState(false);
  const revoked = data.status === "REVOKED";
  const suspended = data.status === "SUSPENDED";
  const valid = data.status === "ACTIVE" && data.signature_valid;
  const tone = revoked
    ? "bg-red-600"
    : suspended
    ? "bg-amber-500"
    : valid
    ? "bg-[#006a61]"
    : "bg-red-600";
  const headline = revoked
    ? "CERTIFICATE REVOKED"
    : suspended
    ? "CERTIFICATE SUSPENDED"
    : valid
    ? "CERTIFICATE VALID"
    : "CERTIFICATE INVALID";

  return (
    <div className="rounded-xl border oxi-border-outline oxi-bg-raised shadow-sm overflow-hidden">
      <div className={`${tone} px-6 py-5 text-center`}>
        {valid ? (
          <ShieldCheck className="mx-auto mb-2 h-9 w-9 text-white" />
        ) : (
          <ShieldAlert className="mx-auto mb-2 h-9 w-9 text-white" />
        )}
        <p className="text-white font-bold tracking-wide text-lg">{headline}</p>
      </div>

      <div className="p-6 space-y-4">
        <Row icon={<User className="h-4 w-4" />} label="Recipient" value={data.recipient_name} />
        <Row icon={<Award className="h-4 w-4" />} label="Certificate" value={data.certificate_id} mono />
        <Row icon={<BadgeCheck className="h-4 w-4" />} label="Credential ID" value={data.credential_id} mono />
        <Row icon={<Award className="h-4 w-4" />} label="Achievement" value={data.achievement_title} />
        <Row icon={<Calendar className="h-4 w-4" />} label="Issued" value={fmt(data.issued_at)} />
        {data.expires_at && (
          <Row icon={<Calendar className="h-4 w-4" />} label="Expires" value={fmt(data.expires_at)} />
        )}
        <Row icon={<Building2 className="h-4 w-4" />} label="Issuer" value={data.issuer_name} />

        <div className="rounded-md bg-[#f4f7ff] border oxi-border-outline p-3 space-y-2">
          <div className="flex items-center gap-2">
            <BadgeCheck className="h-4 w-4 text-[#006a61]" />
            <span className="text-sm font-medium oxi-text-on">W3C VC 2.0 · Open Badges 3.0</span>
          </div>
          <Row icon={<CircleSlash className="h-4 w-4" />} label="Cryptosuite" value={data.cryptosuite || "eddsa-jcs-2022"} mono />
          {data.issuer_did_key && (
            <DidRow did={data.issuer_did_key} />
          )}
        </div>

        <div className="flex items-center justify-between pt-1">
          <span className="text-sm oxi-text-on-variant">Status</span>
          <span className="flex items-center gap-2 text-sm font-medium oxi-text-on">
            <span className={`inline-block h-2.5 w-2.5 rounded-full ${revoked ? "bg-red-500" : suspended ? "bg-amber-500" : valid ? "bg-emerald-500" : "bg-red-500"}`} />
            {data.status}
          </span>
        </div>

        {data.revoked_at && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
            Revoked: {fmt(data.revoked_at)}
            {data.revocation_reason ? ` — ${data.revocation_reason}` : ""}
          </div>
        )}

        {!data.signature_valid && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
            Cryptographic signature did not verify. This credential may have been tampered with.
          </div>
        )}

        <div className="flex items-center gap-4 pt-2">
          <img src={qrUrl(data.certificate_id)} alt="Verification QR" className="h-20 w-20 border oxi-border-outline rounded" />
          <Button variant="outline" size="sm" onClick={() => setShowHolder(true)}>
            <Fingerprint className="h-4 w-4" /> Verify Holder
          </Button>
        </div>
        {showHolder && (
          <HolderModal certificateId={data.certificate_id} onClose={() => setShowHolder(false)} />
        )}
      </div>
    </div>
  );
}

function HolderModal({
  certificateId,
  onClose,
}: {
  certificateId: string;
  onClose: () => void;
}) {
  const { enabled } = useAuth();
  const [uid, setUid] = useState("");
  const [status, setStatus] = useState<"idle" | "working" | "verified" | "error">("idle");
  const [msg, setMsg] = useState("");
  const [verifiedAt, setVerifiedAt] = useState("");

  useEffect(() => {
    if (!enabled) return;
    authMe()
      .then((me) => {
        if (me.recipient_user_id) setUid(me.recipient_user_id);
        else setMsg("Sign in with your Oxiverse intern account to verify.");
      })
      .catch(() => setMsg("Sign in with your Oxiverse intern account to verify."));
  }, [enabled]);

  async function run() {
    if (!uid) {
      setStatus("error");
      setMsg("Sign in with your Oxiverse intern account first.");
      return;
    }
    setStatus("working");
    setMsg("Awaiting your passkey…");
    try {
      const options = await holderLoginOptions(uid);
      const credential = await startAuthentication({ optionsJSON: options } as any);
      const result = await holderLoginVerify(uid, certificateId, credential);
      if (result.holder_verified) {
        setStatus("verified");
        setVerifiedAt(result.verified_at);
        setMsg(`Holder verified: ${result.recipient_user_id}`);
      } else {
        setStatus("error");
        setMsg("Holder verification failed.");
      }
    } catch (e: any) {
      setStatus("error");
      setMsg(String(e?.message || e));
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={onClose}>
      <div
        className="w-full max-w-sm rounded-xl border oxi-border-outline oxi-bg-raised p-5 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center gap-2">
          <Fingerprint className="h-5 w-5 text-[#006a61]" />
          <span className="font-semibold oxi-text-on">Verify Holder</span>
        </div>
        <p className="text-sm oxi-text-on-variant mb-3">
          Prove control of this credential with your passkey. Separate from certificate authenticity.
        </p>
        {!uid && (
          <div className="mb-3 rounded-md bg-amber-50 border border-amber-200 p-3 text-sm text-amber-700">
            {msg || "Sign in with your Oxiverse intern account to continue."}
          </div>
        )}
        <div className="mt-3 flex items-center justify-between">
          <Button variant="ghost" size="sm" onClick={onClose}>Cancel</Button>
          <Button className="oxi-btn-primary" size="sm" disabled={status === "working" || !uid} onClick={run}>
            {status === "working" ? "Verifying…" : "Verify with Passkey"}
          </Button>
        </div>
        {status === "verified" && (
          <div className="mt-3 rounded-md bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-700">
            ✓ HOLDER VERIFIED — {verifiedAt ? new Date(verifiedAt).toLocaleString() : ""}
          </div>
        )}
        {status === "error" && uid && (
          <div className="mt-3 rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">{msg}</div>
        )}
      </div>
    </div>
  );
}

function Row({
  icon,
  label,
  value,
  mono = false,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="flex items-center gap-2 text-sm oxi-text-on-variant">
        {icon} {label}
      </span>
      <span className={`text-sm font-medium oxi-text-on text-right ${mono ? "font-mono" : ""}`}>
        {value}
      </span>
    </div>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-GB", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

function DidRow({ did }: { did: string }) {
  const [show, setShow] = useState(false);
  const [copied, setCopied] = useState(false);
  const display = show ? did : `${did.slice(0, 14)}…${did.slice(-8)}`;

  function copy() {
    navigator.clipboard?.writeText(did).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  }

  return (
    <div className="flex items-start justify-between gap-4">
      <span className="flex items-center gap-2 text-sm oxi-text-on-variant">
        <CircleSlash className="h-4 w-4" /> Issuer DID
      </span>
      <div className="flex items-center gap-2 max-w-[60%]">
        <code className="font-mono text-sm font-medium oxi-text-on truncate" title={did}>
          {display}
        </code>
        <button
          onClick={() => setShow((s) => !s)}
          className="text-xs oxi-text-on-variant hover:text-[#006a61] underline shrink-0"
          title={show ? "Hide full DID" : "Show full DID"}
        >
          {show ? "hide" : "show"}
        </button>
        <button onClick={copy} className="oxi-text-on-variant hover:text-[#006a61] shrink-0" title="Copy DID">
          {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
        </button>
      </div>
    </div>
  );
}

"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { CostSummary, DocumentPayload, HealthResponse } from "@/lib/types";

interface WorkspaceContextValue {
  docs: DocumentPayload[];
  health: HealthResponse | null;
  cost: CostSummary | null;
  loadingDocs: boolean;
  uploading: boolean;
  uploadProgress: number;
  toast: string | null;
  selectedDocId: string | null;
  setSelectedDocId: (id: string | null) => void;
  refreshDocs: () => Promise<void>;
  refreshStatus: () => Promise<void>;
  uploadFiles: (files: FileList | File[]) => Promise<void>;
  deleteDoc: (id: string) => Promise<void>;
  showToast: (msg: string) => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [docs, setDocs] = useState<DocumentPayload[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [cost, setCost] = useState<CostSummary | null>(null);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [toast, setToast] = useState<string | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 4200);
  }, []);

  const refreshDocs = useCallback(async () => {
    try {
      const list = await api.listDocuments();
      setDocs(list);
      setSelectedDocId((cur) => {
        if (cur && list.some((d) => d.id === cur)) return cur;
        const firstReady = list.find((d) => d.status === "ready");
        return firstReady?.id ?? list[0]?.id ?? null;
      });
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّر تحميل المستندات");
    } finally {
      setLoadingDocs(false);
    }
  }, [showToast]);

  const refreshStatus = useCallback(async () => {
    try {
      const [h, c] = await Promise.all([api.health(), api.costSummary()]);
      setHealth(h);
      setCost(c);
    } catch {
      setHealth(null);
    }
  }, []);

  const uploadFiles = useCallback(
    async (input: FileList | File[]) => {
      const files = Array.from(input).filter(
        (f) => /\.pdf$/i.test(f.name) || f.type === "application/pdf",
      );
      if (!files.length) {
        showToast("يُسمح بملفات PDF فقط.");
        return;
      }
      setUploading(true);
      setUploadProgress(0);
      let ok = 0;
      for (const file of files) {
        try {
          const res = await api.uploadDocument(file, setUploadProgress);
          ok += 1;
          if (res.duplicate) showToast(res.message || "الملف مرفوع مسبقاً (تطابق البصمة).");
          setSelectedDocId(res.document.id);
        } catch (e) {
          showToast(e instanceof ApiError ? e.message : `فشل رفع ${file.name}`);
        }
      }
      setUploading(false);
      setUploadProgress(0);
      if (ok) {
        await refreshDocs();
        // Poll briefly until background extraction finishes.
        for (let i = 0; i < 60; i += 1) {
          await new Promise((r) => window.setTimeout(r, 600));
          const list = await api.listDocuments().catch(() => docs);
          setDocs(list);
          if (list.every((d) => d.status !== "processing")) break;
        }
        await refreshDocs();
      }
    },
    [docs, refreshDocs, showToast],
  );

  const deleteDoc = useCallback(
    async (id: string) => {
      try {
        await api.deleteDocument(id);
        await refreshDocs();
        showToast("تم حذف المستند.");
      } catch (e) {
        showToast(e instanceof Error ? e.message : "تعذّر حذف المستند");
      }
    },
    [refreshDocs, showToast],
  );

  useEffect(() => {
    void refreshDocs();
    void refreshStatus();
    const timer = window.setInterval(() => void refreshStatus(), 15000);
    return () => window.clearInterval(timer);
  }, [refreshDocs, refreshStatus]);

  return (
    <WorkspaceContext.Provider
      value={{
        docs,
        health,
        cost,
        loadingDocs,
        uploading,
        uploadProgress,
        toast,
        selectedDocId,
        setSelectedDocId,
        refreshDocs,
        refreshStatus,
        uploadFiles,
        deleteDoc,
        showToast,
      }}
    >
      {children}
      {toast && (
        <div className="fixed bottom-6 left-6 z-50 max-w-sm rounded-xl bg-ink px-4 py-3 text-sm text-white shadow-xl">
          {toast}
        </div>
      )}
    </WorkspaceContext.Provider>
  );
}

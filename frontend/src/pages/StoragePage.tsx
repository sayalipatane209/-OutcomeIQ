import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Cloud, CloudOff, Download, HardDrive, Search, Trash2, Upload } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Select } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const StoragePage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [uploadCat, setUploadCat] = useState("excel_dataset");
  const [uploading, setUploading] = useState(false);

  const { data: status } = useQuery({ queryKey: ["storage-status"], queryFn: async () => (await api.get("/storage/status")).data });
  const { data: files } = useQuery({
    queryKey: ["storage-files", category, search],
    queryFn: async () => (await api.get("/storage/files", { params: { ...(category ? { category } : {}), ...(search ? { search } : {}) } })).data,
  });

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("category", uploadCat);
      fd.append("access_scope", "private");
      fd.append("file", file);
      await api.post("/storage/upload", fd);
      toast("File Uploaded", `${file.name} saved to private storage.`, "success");
      queryClient.invalidateQueries({ queryKey: ["storage-files"] });
    } catch (err) {
      toast("Upload Failed", extractErrorMessage(err), "error");
    } finally {
      setUploading(false);
    }
  };

  const handleDownload = async (id: number, name: string) => {
    const resp = await api.get(`/storage/files/${id}/download`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([resp.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/storage/files/${id}`);
      toast("File Deleted", "Artifact removed from storage.", "success");
      queryClient.invalidateQueries({ queryKey: ["storage-files"] });
    } catch (err) {
      toast("Delete Failed", extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-2xl font-bold">Cloud & Private File Storage</h1>
        <p className="text-sm text-slate-500">Manage uploaded result sheets, datasets, reports, and ML artifacts with Supabase Storage or Local Mode fallback.</p>
      </div>

      {/* Explicit Connection Status Card (never fakes cloud connection) */}
      <Card className={status?.cloud_connected ? "border-emerald-200 bg-emerald-50/40 dark:bg-emerald-950/20" : "border-amber-200 bg-amber-50/40 dark:bg-amber-950/20"}>
        <CardBody className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            {status?.cloud_connected ? <Cloud className="w-6 h-6 text-emerald-600" /> : <CloudOff className="w-6 h-6 text-amber-600" />}
            <div>
              <p className="text-sm font-semibold">{status?.mode_label || "Checking storage status..."}</p>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                Provider: <strong>{status?.provider}</strong> &bull; Bucket: <code>{status?.bucket}</code>
                {!status?.cloud_connected && " • Provide SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env to enable cloud bucket storage."}
              </p>
            </div>
          </div>
          <Badge variant={status?.cloud_connected ? "success" : "warning"}>
            {status?.cloud_connected ? "Cloud Connected" : "Local Mode"}
          </Badge>
        </CardBody>
      </Card>

      {/* Filter & Upload Toolbar */}
      <Card>
        <CardBody className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative w-60">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search files..." className="pl-9" />
            </div>
            <Select value={category} onChange={(e) => setCategory(e.target.value)} className="w-44">
              <option value="">All Categories</option>
              <option value="ocr_image">OCR Images</option>
              <option value="pdf_source">PDF Sources</option>
              <option value="excel_dataset">Excel Datasets</option>
              <option value="report">Generated Reports</option>
              <option value="mapping_export">Mapping Exports</option>
            </Select>
          </div>
          <div className="flex items-center gap-2">
            <Select value={uploadCat} onChange={(e) => setUploadCat(e.target.value)} className="w-40">
              <option value="excel_dataset">Excel Dataset</option>
              <option value="ocr_image">Result Image</option>
              <option value="pdf_source">PDF Document</option>
            </Select>
            <label className="cursor-pointer inline-flex items-center gap-2 h-9 px-4 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700">
              <Upload className="w-3.5 h-3.5" /> {uploading ? "Uploading..." : "Upload File"}
              <input type="file" className="hidden" onChange={handleUpload} />
            </label>
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader><h3 className="text-sm font-semibold">Stored Artifacts ({(files || []).length})</h3></CardHeader>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-3 text-left">Filename</th>
                <th className="p-3 text-center">Category</th>
                <th className="p-3 text-center">Size</th>
                <th className="p-3 text-center">Provider</th>
                <th className="p-3 text-center">Scope</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(files || []).map((f: any) => (
                <tr key={f.id}>
                  <td className="p-3 font-medium flex items-center gap-2">
                    <HardDrive className="w-3.5 h-3.5 text-indigo-500" /> {f.original_filename}
                  </td>
                  <td className="p-3 text-center"><Badge variant="outline">{f.category}</Badge></td>
                  <td className="p-3 text-center tabular-nums">{Math.max(1, Math.round(f.file_size / 1024))} KB</td>
                  <td className="p-3 text-center uppercase">{f.storage_provider}</td>
                  <td className="p-3 text-center">{f.access_scope}</td>
                  <td className="p-3 text-right">
                    <div className="inline-flex gap-1">
                      <Button size="sm" variant="ghost" onClick={() => handleDownload(f.id, f.original_filename)}>
                        <Download className="w-3.5 h-3.5" />
                      </Button>
                      {(user?.role === "admin" || user?.role === "faculty") && (
                        <Button size="sm" variant="ghost" onClick={() => handleDelete(f.id)}>
                          <Trash2 className="w-3.5 h-3.5 text-rose-500" />
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>
    </div>
  );
};

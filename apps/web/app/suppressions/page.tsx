"use client";

import { useEffect, useState } from "react";
import { apiGet, apiSend } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Suppression = { id: number; type: string; value: string; reason: string };

export default function SuppressionsPage() {
  const { t } = useI18n();
  const [items, setItems] = useState<Suppression[]>([]);
  const [type, setType] = useState("domain");
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setItems(await apiGet<Suppression[]>("/suppressions"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function create() {
    try {
      await apiSend("POST", "/suppressions", { type, value, reason: "ui" });
      setValue("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "拉黑失败");
    }
  }

  async function remove(item: Suppression) {
    await apiSend("DELETE", `/suppressions/${item.id}`);
    load();
  }

  return (
    <div>
      <h1>{t.suppressions}</h1>
      <div className="card">
        <div className="row">
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="domain">域名</option>
            <option value="email">邮箱</option>
            <option value="phone">电话</option>
          </select>
          <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="值" />
          <button className="primary" onClick={create}>添加</button>
        </div>
        {error && <div className="error-box">{error}</div>}
      </div>
      <div className="card" style={{ padding: 0 }}>
        <table>
          <thead><tr><th>类型</th><th>值</th><th>原因</th><th>操作</th></tr></thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>{item.type}</td>
                <td>{item.value}</td>
                <td>{item.reason}</td>
                <td><button className="danger" onClick={() => remove(item)}>移除</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

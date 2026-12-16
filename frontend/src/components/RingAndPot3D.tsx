import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import * as THREE from "three";

import { formatBirr } from "../lib/format";
import type { Cycle, Membership, Obligation } from "../types/api";
import { StatusBadge } from "./ui";

export interface RingMemberNode {
  slot: number;
  membership: Membership;
  status: "paid" | "late" | "due";
  obligation?: Obligation;
  isRecipient: boolean;
}

const BEAD_HEX: Record<RingMemberNode["status"], number> = {
  paid: 0x1f8a57,
  due: 0xe4a81e,
  late: 0xb5192b,
};

function obligationToRingStatus(ob?: Obligation): RingMemberNode["status"] {
  if (!ob) return "due";
  if (ob.status === "paid" || ob.status === "covered") return "paid";
  if (ob.status === "late" || ob.status === "cure" || ob.status === "defaulted") return "late";
  return "due";
}

function createMesobTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 1024;
  canvas.height = 512;
  const g = canvas.getContext("2d");
  if (g) {
    const cols = ["#B5192B", "#1F8A57", "#2B2379", "#B5192B"];
    const rows = 9;
    const seg = 24;
    const cw = 1024 / seg;
    const rh = 512 / rows;
    const cell = 7;
    for (let r = 0; r < rows; r++) {
      for (let s = 0; s < seg; s++) {
        const band = r === 2 || r === 5;
        const col = band
          ? s % 6 < 3
            ? "#2B2379"
            : "#1F8A57"
          : cols[(Math.floor(s / 3) + (r % 2) + Math.floor(r / 3)) % 4];
        const x0 = s * cw;
        const y0 = r * rh;
        g.fillStyle = col;
        g.fillRect(x0, y0, cw + 1, rh + 1);
        for (let y = 0; y < rh; y += cell) {
          for (let x = 0; x < cw; x += cell) {
            if ((Math.floor(x / cell) + Math.floor(y / cell)) % 2 === 0) {
              g.fillStyle = "rgba(213,170,118,.8)";
              g.fillRect(x0 + x + 1, y0 + y + 1, cell - 2, cell - 2);
            }
          }
        }
      }
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.anisotropy = 4;
  return tex;
}

export function RingAndPot3D({
  memberCount,
  contribution,
  memberships,
  activeCycle,
  obligations,
  onSelectMembership,
}: {
  memberCount: number;
  contribution: string;
  memberships: Membership[];
  activeCycle: Cycle | null;
  obligations: Obligation[];
  onSelectMembership?: (membershipId: string) => void;
}) {
  const { t } = useTranslation();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [webglFailed, setWebglFailed] = useState(false);
  const [announcement, setAnnouncement] = useState("");

  const nodes: RingMemberNode[] = useMemo(() => {
    const confirmed = memberships
      .filter((m) => m.slot !== null && (m.status === "active" || m.status === "approved"))
      .sort((a, b) => (a.slot ?? 999) - (b.slot ?? 999));

    const obByMembership = new Map<string, Obligation>();
    if (activeCycle) {
      for (const ob of obligations) {
        if (ob.cycle === activeCycle.id) {
          obByMembership.set(ob.membership, ob);
        }
      }
    }

    return confirmed.map((m) => {
      const ob = obByMembership.get(m.id);
      return {
        slot: m.slot ?? 0,
        membership: m,
        status: obligationToRingStatus(ob),
        obligation: ob,
        isRecipient: Boolean(activeCycle && activeCycle.recipient === m.id),
      };
    });
  }, [memberships, activeCycle, obligations]);

  const paidCount = useMemo(() => {
    if (activeCycle) return activeCycle.paid_count;
    return nodes.filter((n) => n.status === "paid").length;
  }, [activeCycle, nodes]);

  const totalCount = activeCycle?.total_count || Math.max(nodes.length, memberCount);
  const recipientIndex = Math.max(
    0,
    nodes.findIndex((n) => n.isRecipient),
  );

  const syncRef = useRef<(() => void) | null>(null);
  const nodesRef = useRef(nodes);
  const targetRotRef = useRef(0);
  const paidRatioRef = useRef(0);

  useEffect(() => {
    nodesRef.current = nodes;
    paidRatioRef.current = totalCount > 0 ? Math.min(1, paidCount / totalCount) : 0;
    targetRotRef.current = nodes.length > 0 ? (-recipientIndex * 2 * Math.PI) / nodes.length : 0;
    syncRef.current?.();
  }, [nodes, paidCount, totalCount, recipientIndex]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || nodes.length === 0) return;

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    } catch {
      queueMicrotask(() => setWebglFailed(true));
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 900 / 700, 0.1, 100);

    scene.add(new THREE.HemisphereLight(0xffffff, 0x7a6458, 0.95));
    const dirLight = new THREE.DirectionalLight(0xffffff, 0.8);
    dirLight.position.set(4, 8, 5);
    scene.add(dirLight);

    const tex = createMesobTexture();
    const pts: THREE.Vector2[] = [];
    for (let i = 0; i <= 26; i++) {
      const r = (2.6 * i) / 26;
      pts.push(new THREE.Vector2(Math.max(r, 0.001), 0.9 * Math.pow(r / 2.6, 2.2)));
    }
    const bowlGeo = new THREE.LatheGeometry(pts, 96);
    const bowlMat = new THREE.MeshStandardMaterial({
      map: tex,
      roughness: 0.8,
      side: THREE.DoubleSide,
    });
    const bowl = new THREE.Mesh(bowlGeo, bowlMat);
    bowl.position.y = 0.5;
    scene.add(bowl);

    const footGeo = new THREE.CylinderGeometry(1.2, 1.7, 0.5, 48);
    const footMat = new THREE.MeshStandardMaterial({ color: 0x5a3a2a, roughness: 0.9 });
    const foot = new THREE.Mesh(footGeo, footMat);
    foot.position.y = 0.25;
    scene.add(foot);

    const goldGeo = new THREE.CylinderGeometry(1, 1, 0.06, 64);
    const goldMat = new THREE.MeshStandardMaterial({
      color: 0xe4a81e,
      metalness: 0.55,
      roughness: 0.35,
      emissive: 0x3a2600,
    });
    const gold = new THREE.Mesh(goldGeo, goldMat);
    scene.add(gold);

    const ring = new THREE.Group();
    ring.position.y = 0.9;
    scene.add(ring);

    const beadGeo = new THREE.SphereGeometry(0.36, 28, 20);
    const haloGeo = new THREE.TorusGeometry(0.56, 0.055, 12, 40);
    const beads: THREE.Mesh[] = [];
    const beadMaterials: THREE.MeshStandardMaterial[] = [];
    const haloMaterials: THREE.MeshStandardMaterial[] = [];

    nodes.forEach((node, i) => {
      const angle = (i * 2 * Math.PI) / nodes.length;
      const bMat = new THREE.MeshStandardMaterial({
        color: BEAD_HEX[node.status],
        roughness: 0.45,
      });
      const hMat = new THREE.MeshStandardMaterial({ color: 0xe4a81e, emissive: 0x6a4a00 });
      beadMaterials.push(bMat);
      haloMaterials.push(hMat);

      const bead = new THREE.Mesh(beadGeo, bMat);
      bead.position.set(Math.sin(angle) * 3.9, 0, Math.cos(angle) * 3.9);
      bead.userData = { index: i };

      const halo = new THREE.Mesh(haloGeo, hMat);
      halo.rotation.x = Math.PI / 2;
      halo.visible = node.isRecipient;
      bead.add(halo);
      bead.userData.halo = halo;

      ring.add(bead);
      beads.push(bead);
    });

    const syncScene = () => {
      const ratio = paidRatioRef.current;
      const level = 0.06 + ratio * 0.62;
      const radius = 2.6 * Math.pow(level / 0.9, 1 / 2.2) * 0.96;
      gold.scale.set(radius, 1, radius);
      gold.position.y = 0.5 + level;

      nodesRef.current.forEach((n, idx) => {
        const b = beads[idx];
        if (!b) return;
        (b.material as THREE.MeshStandardMaterial).color.setHex(BEAD_HEX[n.status]);
        b.scale.setScalar(n.isRecipient ? 1.35 : 1);
        const halo = b.userData.halo as THREE.Mesh | undefined;
        if (halo) halo.visible = n.isRecipient;
      });
    };
    syncRef.current = syncScene;
    syncScene();

    const fit = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      const w = parent.clientWidth || 560;
      const h = Math.round(w * 0.72);
      renderer.setSize(w, h, false);
      canvas.style.height = `${h}px`;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    fit();
    window.addEventListener("resize", fit);

    let px = 0.5;
    const onPointerMove = (e: PointerEvent) => {
      if (reducedMotion) return;
      const rect = canvas.getBoundingClientRect();
      px = (e.clientX - rect.left) / rect.width;
    };
    canvas.addEventListener("pointermove", onPointerMove);

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const onClick = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      pointer.set(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1,
      );
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(beads)[0];
      if (hit) {
        const idx = hit.object.userData.index as number;
        const node = nodesRef.current[idx];
        if (node) {
          setAnnouncement(
            `${node.membership.full_name}: Slot ${node.slot} (${node.membership.tier || "—"}) · ${node.status}`,
          );
          onSelectMembership?.(node.membership.id);
        }
      }
    };
    canvas.addEventListener("click", onClick);

    let currentRot = targetRotRef.current;
    let rafId = 0;
    const loop = (time: number) => {
      rafId = window.requestAnimationFrame(loop);
      const target = targetRotRef.current;
      currentRot = reducedMotion ? target : currentRot + (target - currentRot) * 0.07;
      ring.rotation.y = currentRot;
      const pulse = reducedMotion ? 0 : Math.sin(time / 900) * 0.04;
      for (const b of beads) {
        const halo = b.userData.halo as THREE.Mesh | undefined;
        if (halo) halo.scale.setScalar(1 + (halo.visible ? pulse : 0));
      }
      camera.position.set((px - 0.5) * 1.6, 5.4, 8.2);
      camera.lookAt(0, 0.4, 0);
      renderer.render(scene, camera);
    };
    rafId = window.requestAnimationFrame(loop);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", fit);
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("click", onClick);
      syncRef.current = null;
      tex.dispose();
      bowlGeo.dispose();
      bowlMat.dispose();
      footGeo.dispose();
      footMat.dispose();
      goldGeo.dispose();
      goldMat.dispose();
      beadGeo.dispose();
      haloGeo.dispose();
      beadMaterials.forEach((m) => m.dispose());
      haloMaterials.forEach((m) => m.dispose());
      renderer.dispose();
    };
    // Rebuild meshes only when slot count changes; state updates flow through syncScene.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes.length]);

  const potSoFar = paidCount * Number(contribution || 0);
  const grossPot = totalCount * Number(contribution || 0);

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
      <div className="patch-card patch-top-indigo overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
          <div>
            <h2 className="font-display text-lg font-semibold text-[var(--ink)]">
              {t("workspace.ring.title")}
            </h2>
            <p className="text-xs text-[var(--muted)]">{t("workspace.ring.subtitle")}</p>
          </div>
          {activeCycle && (
            <span className="rounded-full bg-[var(--ochre)]/25 px-3 py-1 text-xs font-semibold text-[var(--ink)] tabular-nums">
              {t("workspace.ring.cycleLabel", {
                current: activeCycle.number,
                total: memberCount,
              })}
            </span>
          )}
        </div>

        <div className="relative bg-[var(--card)]">
          {webglFailed || nodes.length === 0 ? (
            <p className="p-6 text-sm text-[var(--muted)]">
              {nodes.length === 0
                ? t("workspace.ring.noActiveCycle")
                : t("workspace.ring.fallback")}
            </p>
          ) : (
            <canvas
              ref={canvasRef}
              width={900}
              height={648}
              className="block w-full cursor-pointer touch-pan-y"
              role="img"
              aria-label={t("workspace.ring.subtitle")}
            />
          )}
        </div>

        <div
          className="border-t border-[var(--line)] px-4 py-3 text-sm font-medium text-[var(--ink)] tabular-nums"
          aria-live="polite"
        >
          {announcement ? (
            <span>{announcement}</span>
          ) : activeCycle ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {t("workspace.ring.potProgress", {
                  paid: paidCount,
                  total: totalCount,
                  pot: formatBirr(potSoFar),
                })}
              </span>
              {activeCycle.recipient_name && (
                <span className="text-[var(--emerald-text)]">
                  {t("workspace.ring.recipientReceives", {
                    name: activeCycle.recipient_name,
                    slot: activeCycle.recipient_slot ?? "—",
                    gross: formatBirr(grossPot),
                  })}
                </span>
              )}
            </div>
          ) : (
            <span className="text-[var(--muted)]">{t("workspace.ring.noActiveCycle")}</span>
          )}
        </div>
      </div>

      <aside className="patch-card patch-top-ochre p-4">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-display text-base font-semibold text-[var(--ink)]">
            {t("workspace.tabs.members")}
          </h3>
          <span className="text-xs font-semibold text-[var(--muted)] tabular-nums">
            {nodes.length} / {memberCount}
          </span>
        </div>
        <ol className="space-y-1.5 text-sm">
          {nodes.map((node) => (
            <li
              key={node.membership.id}
              className={`flex items-center gap-2 rounded px-2.5 py-1.5 ${
                node.isRecipient ? "bg-[var(--ochre)]/25 font-semibold" : "hover:bg-[var(--ink)]/4"
              }`}
            >
              <span
                className={`h-3 w-3 shrink-0 rounded-full border-2 border-[var(--ink)] ${
                  node.status === "paid"
                    ? "bg-[var(--emerald)]"
                    : node.status === "late"
                      ? "bg-[var(--crimson)]"
                      : "bg-[var(--ochre)]"
                }`}
              />
              <span className="w-5 text-xs text-[var(--muted)] tabular-nums">#{node.slot}</span>
              <span className="truncate text-[var(--ink)]">{node.membership.full_name}</span>
              <span className="ml-auto flex items-center gap-1.5">
                {node.membership.tier && (
                  <span className="text-[11px] uppercase text-[var(--muted)]">
                    {node.membership.tier}
                  </span>
                )}
                {node.obligation && <StatusBadge value={node.obligation.status} />}
              </span>
            </li>
          ))}
        </ol>
      </aside>
    </div>
  );
}

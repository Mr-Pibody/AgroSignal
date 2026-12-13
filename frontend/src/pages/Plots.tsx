/** Liste des parcelles : filtres serveur, pagination, création, import CSV. */

import { zodResolver } from "@hookform/resolvers/zod";
import { useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";
import {
  useCreatePlot,
  useEnums,
  useFarms,
  useImportPlots,
  usePlots,
  type CreatePlotBody,
} from "../api/hooks";
import type { ImportResult } from "../api/types";
import { useAuth } from "../auth";
import {
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Modal,
  Notice,
  Pagination,
  useToast,
} from "../components/ui";
import { IconPlus, IconUpload } from "../components/icons";
import { cropLabels, formatArea, formatDate, irrigationLabels } from "../lib/format";

const plotSchema = z.object({
  farm_id: z.string().min(1, "Sélectionnez une exploitation"),
  name: z.string().min(1, "Nom requis").max(160),
  area_ha: z.coerce.number().positive("La superficie doit être strictement positive"),
  latitude: z.coerce.number().min(-90, "Latitude entre -90 et 90").max(90, "Latitude entre -90 et 90"),
  longitude: z.coerce
    .number()
    .min(-180, "Longitude entre -180 et 180")
    .max(180, "Longitude entre -180 et 180"),
  soil_type: z.string().max(80).optional(),
  irrigation_type: z.string().optional(),
  crop_code: z.string().optional(),
  variety: z.string().max(120).optional(),
  planting_date: z.string().optional(),
  expected_harvest_date: z.string().optional(),
  growth_stage: z.string().max(60).optional(),
});
type PlotForm = z.input<typeof plotSchema>;

export function PlotsPage() {
  const { canWrite } = useAuth();
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [crop, setCrop] = useState("");
  const [region, setRegion] = useState("");
  const [irrigation, setIrrigation] = useState("");
  const [creating, setCreating] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const enums = useEnums();
  const farms = useFarms(1, "", 100);
  const importPlots = useImportPlots();
  const query = usePlots({
    page,
    page_size: 12,
    search: search || undefined,
    crop_code: crop || undefined,
    region: region || undefined,
    irrigation_type: irrigation || undefined,
  });

  const onImport = async (file: File | undefined) => {
    if (!file) return;
    try {
      const result = await importPlots.mutateAsync(file);
      setImportResult(result);
      toast(
        `${result.created} parcelle(s) importée(s), ${result.errors} ligne(s) en erreur.`,
        result.errors > 0 ? "error" : "success",
      );
    } catch (error) {
      toast((error as Error).message, "error");
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Parcelles</h1>
          <p>
            Superficie en hectares, coordonnées WGS84 et cycle cultural en cours. Les filtres sont
            appliqués côté serveur.
          </p>
        </div>
        {canWrite ? (
          <div className="page-head-actions">
            <input
              ref={fileRef}
              type="file"
              accept=".csv"
              className="visually-hidden"
              aria-label="Importer un fichier CSV de parcelles"
              onChange={(event) => void onImport(event.target.files?.[0])}
            />
            <button
              type="button"
              className="btn"
              onClick={() => fileRef.current?.click()}
              disabled={importPlots.isPending}
            >
              <IconUpload size={15} />
              {importPlots.isPending ? "Import…" : "Importer un CSV"}
            </button>
            <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>
              <IconPlus size={15} />
              Nouvelle parcelle
            </button>
          </div>
        ) : null}
      </div>

      {importResult ? (
        <div style={{ marginBottom: 16 }}>
          <Notice variant={importResult.errors > 0 ? "warn" : "ok"}>
            <strong>
              Import terminé : {importResult.created} créée(s), {importResult.errors} erreur(s).
            </strong>
            <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
              {importResult.rows
                .filter((row) => row.status === "error")
                .slice(0, 4)
                .map((row) => (
                  <li key={row.line}>
                    ligne {row.line} : {row.message}
                  </li>
                ))}
            </ul>
          </Notice>
        </div>
      ) : null}

      <Card bodyClass="tight" className="card">
        <div className="filters" style={{ borderRadius: 8 }}>
          <div className="field">
            <label htmlFor="f-search">Recherche</label>
            <input
              id="f-search"
              type="search"
              placeholder="Nom de parcelle…"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="f-crop">Culture</label>
            <select
              id="f-crop"
              value={crop}
              onChange={(event) => {
                setCrop(event.target.value);
                setPage(1);
              }}
            >
              <option value="">Toutes</option>
              {(enums.data?.crops ?? []).map((item) => (
                <option key={item.code} value={item.code}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="f-region">Région</label>
            <select
              id="f-region"
              value={region}
              onChange={(event) => {
                setRegion(event.target.value);
                setPage(1);
              }}
            >
              <option value="">Toutes</option>
              {(enums.data?.regions ?? []).map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="f-irr">Irrigation</label>
            <select
              id="f-irr"
              value={irrigation}
              onChange={(event) => {
                setIrrigation(event.target.value);
                setPage(1);
              }}
            >
              <option value="">Toutes</option>
              {Object.entries(irrigationLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setSearch("");
              setCrop("");
              setRegion("");
              setIrrigation("");
              setPage(1);
            }}
          >
            Réinitialiser
          </button>
        </div>

        {query.isLoading ? (
          <Loading />
        ) : query.isError ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        ) : (query.data?.items.length ?? 0) === 0 ? (
          <EmptyState title="Aucune parcelle ne correspond">
            Ajustez les filtres, ou créez une nouvelle parcelle pour ce domaine.
          </EmptyState>
        ) : (
          <>
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>Parcelle</th>
                    <th>Exploitation · région</th>
                    <th>Culture en cours</th>
                    <th className="num">Surface</th>
                    <th>Plantation</th>
                    <th className="num">Alertes</th>
                  </tr>
                </thead>
                <tbody>
                  {(query.data?.items ?? []).map((plot) => (
                    <tr key={plot.id}>
                      <td>
                        <Link to={`/parcelles/${plot.id}`}>{plot.name}</Link>
                        <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)" }}>
                          {plot.soil_type ?? "sol non renseigné"}
                          {plot.irrigation_type ? ` · ${irrigationLabels[plot.irrigation_type]}` : ""}
                        </div>
                      </td>
                      <td>
                        {plot.farm?.name}
                        <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)" }}>
                          {plot.farm?.region}
                        </div>
                      </td>
                      <td>
                        {plot.active_cycle ? (
                          <>
                            {cropLabels[plot.active_cycle.crop_code] ?? plot.active_cycle.crop_code}
                            <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)" }}>
                              {plot.active_cycle.growth_stage ?? "stade non renseigné"}
                            </div>
                          </>
                        ) : (
                          <span className="empty-inline">aucun cycle</span>
                        )}
                      </td>
                      <td className="num">{formatArea(plot.area_ha)}</td>
                      <td>{plot.active_cycle ? formatDate(plot.active_cycle.planting_date) : "—"}</td>
                      <td className="num">
                        {plot.open_alert_count > 0 ? (
                          <span className="badge badge-medium">{plot.open_alert_count}</span>
                        ) : (
                          "0"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={query.data?.page ?? 1}
              pages={query.data?.pages ?? 1}
              total={query.data?.total ?? 0}
              onChange={setPage}
              label="parcelles"
            />
          </>
        )}
      </Card>

      {creating ? (
        <CreatePlotModal
          onClose={() => setCreating(false)}
          farms={(farms.data?.items ?? []).map((farm) => ({ id: farm.id, name: farm.name }))}
          completed={() => setCreating(false)}
        />
      ) : null}
    </>
  );
}

function CreatePlotModal({
  onClose,
  farms,
  completed,
}: {
  onClose: () => void;
  farms: { id: string; name: string }[];
  completed: () => void;
}) {
  const create = useCreatePlot();
  const enums = useEnums();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<PlotForm>({
    resolver: zodResolver(plotSchema),
    defaultValues: {
      farm_id: farms[0]?.id ?? "",
      irrigation_type: "rain_fed",
      crop_code: "maize",
      planting_date: new Date().toISOString().slice(0, 10),
    },
  });

  const onSubmit = async (values: PlotForm) => {
    const body: CreatePlotBody = {
      farm_id: values.farm_id,
      name: values.name,
      area_ha: Number(values.area_ha),
      latitude: Number(values.latitude),
      longitude: Number(values.longitude),
      soil_type: values.soil_type || null,
      irrigation_type: values.irrigation_type || null,
      cycle: values.crop_code
        ? {
            crop_code: values.crop_code,
            variety: values.variety || null,
            planting_date: values.planting_date || new Date().toISOString().slice(0, 10),
            expected_harvest_date: values.expected_harvest_date || null,
            growth_stage: values.growth_stage || null,
          }
        : null,
    };
    try {
      await create.mutateAsync(body);
      toast("Parcelle créée. Elle apparaît sur la carte et dans le tableau de bord.");
      completed();
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  return (
    <Modal
      title="Nouvelle parcelle"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose}>
            Annuler
          </button>
          <button
            type="submit"
            form="create-plot-form"
            className="btn btn-primary"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Création…" : "Créer la parcelle"}
          </button>
        </>
      }
    >
      {farms.length === 0 ? (
        <Notice variant="warn">
          Créez d'abord une exploitation dans l'espace « Exploitations ».
        </Notice>
      ) : (
        <form id="create-plot-form" onSubmit={handleSubmit(onSubmit)} noValidate>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-farm">Exploitation</label>
              <select id="p-farm" {...register("farm_id")}>
                {farms.map((farm) => (
                  <option key={farm.id} value={farm.id}>
                    {farm.name}
                  </option>
                ))}
              </select>
              {errors.farm_id ? <span className="error">{errors.farm_id.message}</span> : null}
            </div>
            <div className="field">
              <label htmlFor="p-name">Nom de la parcelle</label>
              <input id="p-name" type="text" aria-invalid={Boolean(errors.name)} {...register("name")} />
              {errors.name ? <span className="error">{errors.name.message}</span> : null}
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-area">Superficie (ha)</label>
              <input
                id="p-area"
                type="number"
                step="0.01"
                min="0.01"
                aria-invalid={Boolean(errors.area_ha)}
                {...register("area_ha")}
              />
              {errors.area_ha ? <span className="error">{errors.area_ha.message}</span> : null}
            </div>
            <div className="field">
              <label htmlFor="p-irr">Irrigation</label>
              <select id="p-irr" {...register("irrigation_type")}>
                {Object.entries(irrigationLabels).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-lat">Latitude (°)</label>
              <input
                id="p-lat"
                type="number"
                step="0.000001"
                aria-invalid={Boolean(errors.latitude)}
                {...register("latitude")}
              />
              {errors.latitude ? <span className="error">{errors.latitude.message}</span> : null}
            </div>
            <div className="field">
              <label htmlFor="p-lon">Longitude (°)</label>
              <input
                id="p-lon"
                type="number"
                step="0.000001"
                aria-invalid={Boolean(errors.longitude)}
                {...register("longitude")}
              />
              {errors.longitude ? <span className="error">{errors.longitude.message}</span> : null}
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-soil">Type de sol (facultatif)</label>
              <input id="p-soil" type="text" {...register("soil_type")} />
            </div>
            <div className="field">
              <label htmlFor="p-crop">Culture</label>
              <select id="p-crop" {...register("crop_code")}>
                <option value="">Aucun cycle pour l'instant</option>
                {(enums.data?.crops ?? []).map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-plant">Date de plantation</label>
              <input id="p-plant" type="date" {...register("planting_date")} />
            </div>
            <div className="field">
              <label htmlFor="p-harvest">Récolte prévisionnelle</label>
              <input id="p-harvest" type="date" {...register("expected_harvest_date")} />
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label htmlFor="p-variety">Variété</label>
              <input id="p-variety" type="text" {...register("variety")} />
            </div>
            <div className="field">
              <label htmlFor="p-stage">Stade cultural</label>
              <input id="p-stage" type="text" {...register("growth_stage")} />
            </div>
          </div>
          <p className="hint">
            Les coordonnées sont stockées en WGS84 et affichées sur la carte. La récolte
            prévisionnelle doit être postérieure à la plantation.
          </p>
        </form>
      )}
    </Modal>
  );
}

/** Exploitations : liste, création, rattachement des parcelles. */

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";
import { useCreateFarm, useEnums, useFarms } from "../api/hooks";
import { useAuth } from "../auth";
import {
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Modal,
  Pagination,
  useToast,
} from "../components/ui";
import { IconPlus } from "../components/icons";
import { formatDate, formatNumber } from "../lib/format";

const farmSchema = z.object({
  name: z.string().min(1, "Nom requis").max(160),
  region: z.string().min(1, "Région requise").max(120),
  country_code: z
    .string()
    .length(2, "Code pays sur 2 lettres (ISO 3166-1)")
    .regex(/^[A-Za-z]{2}$/, "Deux lettres attendues"),
});
type FarmForm = z.input<typeof farmSchema>;

export function FarmsPage() {
  const { canWrite } = useAuth();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);
  const farms = useFarms(page, search);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Exploitations</h1>
          <p>
            Une exploitation regroupe vos parcelles. Un opérateur ne voit que ses propres
            exploitations ; les rôles administrateur et gestionnaire ont une vue globale.
          </p>
        </div>
        {canWrite ? (
          <div className="page-head-actions">
            <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>
              <IconPlus size={15} />
              Nouvelle exploitation
            </button>
          </div>
        ) : null}
      </div>

      <Card bodyClass="tight">
        <div className="filters" style={{ borderRadius: 8 }}>
          <div className="field">
            <label htmlFor="farm-search">Recherche</label>
            <input
              id="farm-search"
              type="search"
              placeholder="Nom ou région…"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setSearch("");
              setPage(1);
            }}
          >
            Réinitialiser
          </button>
        </div>

        {farms.isLoading ? (
          <Loading />
        ) : farms.isError ? (
          <ErrorState error={farms.error} onRetry={() => void farms.refetch()} />
        ) : (farms.data?.items.length ?? 0) === 0 ? (
          <EmptyState title="Aucune exploitation">
            Créez une exploitation pour y rattacher vos parcelles.
          </EmptyState>
        ) : (
          <>
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>Exploitation</th>
                    <th>Région</th>
                    <th>Pays</th>
                    <th className="num">Parcelles</th>
                    <th>Créée le</th>
                  </tr>
                </thead>
                <tbody>
                  {(farms.data?.items ?? []).map((farm) => (
                    <tr key={farm.id}>
                      <td>
                        {farm.name} {farm.is_demo ? <span className="badge badge-warn">démo</span> : null}
                      </td>
                      <td>{farm.region}</td>
                      <td>{farm.country_code}</td>
                      <td className="num">
                        <Link to={`/parcelles?farm=${farm.id}`}>{formatNumber(farm.plot_count)}</Link>
                      </td>
                      <td>{formatDate(farm.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={farms.data?.page ?? 1}
              pages={farms.data?.pages ?? 1}
              total={farms.data?.total ?? 0}
              onChange={setPage}
              label="exploitations"
            />
          </>
        )}
      </Card>

      {creating ? <CreateFarmModal onClose={() => setCreating(false)} /> : null}
    </>
  );
}

function CreateFarmModal({ onClose }: { onClose: () => void }) {
  const create = useCreateFarm();
  const enums = useEnums();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FarmForm>({
    resolver: zodResolver(farmSchema),
    defaultValues: { region: "LITTORAL", country_code: "BJ" },
  });

  const onSubmit = async (values: FarmForm) => {
    try {
      await create.mutateAsync({
        name: values.name,
        region: values.region.toUpperCase(),
        country_code: values.country_code.toUpperCase(),
      });
      toast("Exploitation créée. Vous pouvez maintenant y ajouter des parcelles.");
      onClose();
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  return (
    <Modal
      title="Nouvelle exploitation"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose}>
            Annuler
          </button>
          <button
            type="submit"
            form="create-farm-form"
            className="btn btn-primary"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Création…" : "Créer"}
          </button>
        </>
      }
    >
      <form id="create-farm-form" onSubmit={handleSubmit(onSubmit)} noValidate>
        <div className="field">
          <label htmlFor="farm-name">Nom de l'exploitation</label>
          <input
            id="farm-name"
            type="text"
            aria-invalid={Boolean(errors.name)}
            {...register("name")}
          />
          {errors.name ? <span className="error">{errors.name.message}</span> : null}
        </div>
        <div className="form-row">
          <div className="field">
            <label htmlFor="farm-region">Région</label>
            <select id="farm-region" {...register("region")}>
              {(enums.data?.regions ?? ["LITTORAL", "ZOU", "ATACORA"]).map((region) => (
                <option key={region} value={region}>
                  {region}
                </option>
              ))}
            </select>
            {errors.region ? <span className="error">{errors.region.message}</span> : null}
          </div>
          <div className="field">
            <label htmlFor="farm-country">Code pays</label>
            <input
              id="farm-country"
              type="text"
              maxLength={2}
              aria-invalid={Boolean(errors.country_code)}
              {...register("country_code")}
            />
            {errors.country_code ? (
              <span className="error">{errors.country_code.message}</span>
            ) : null}
          </div>
        </div>
      </form>
    </Modal>
  );
}

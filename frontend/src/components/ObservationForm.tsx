/** Formulaire rapide d'observation — React Hook Form + Zod, pensé mobile d'abord. */

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useCreateObservation } from "../api/hooks";
import { useToast } from "./ui";

const schema = z
  .object({
    observation_type: z.enum([
      "crop_condition",
      "soil_moisture",
      "rainfall",
      "pest_symptom",
      "irrigation",
      "field_work",
      "other",
    ]),
    observed_at: z.string().min(1, "Date et heure requises"),
    numeric: z.string().optional(),
    unit: z.string().optional(),
    condition: z.enum(["good", "fair", "bad", "critical", ""]).optional(),
    severity: z.string().optional(),
    text: z.string().optional(),
    notes: z.string().max(2000, "2000 caractères maximum").optional(),
  })
  .superRefine((values, ctx) => {
    const needsNumber = ["soil_moisture", "rainfall", "irrigation"].includes(values.observation_type);
    if (needsNumber) {
      const parsed = Number(values.numeric);
      if (values.numeric === undefined || values.numeric === "" || Number.isNaN(parsed)) {
        ctx.addIssue({ code: "custom", path: ["numeric"], message: "Valeur numérique requise" });
      } else if (parsed < 0) {
        ctx.addIssue({ code: "custom", path: ["numeric"], message: "La valeur doit être positive" });
      }
    }
    if (values.observation_type === "pest_symptom" && !values.text && !values.notes) {
      ctx.addIssue({
        code: "custom",
        path: ["text"],
        message: "Décrivez le ravageur ou le symptôme observé",
      });
    }
  });

type FormValues = z.infer<typeof schema>;

function localNow(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset();
  return new Date(now.getTime() - offset * 60000).toISOString().slice(0, 16);
}

const NUMERIC_TYPES = ["soil_moisture", "rainfall", "irrigation"];
const CONDITION_TYPES = ["crop_condition"];

export function ObservationForm({
  plotId,
  onDone,
}: {
  plotId: string;
  onDone?: () => void;
}) {
  const create = useCreateObservation(plotId);
  const toast = useToast();
  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      observation_type: "crop_condition",
      observed_at: localNow(),
      condition: "good",
      severity: "1",
    },
  });

  // react-hook-form expose `watch` : l'API n'est pas mémorisable, le composant est
  // volontairement non mémoïsé (avertissement du compilateur React sans impact ici).
  // eslint-disable-next-line react-hooks/incompatible-library
  const type = watch("observation_type");
  const isNumeric = NUMERIC_TYPES.includes(type);
  const isCondition = CONDITION_TYPES.includes(type);

  const onSubmit = async (values: FormValues) => {
    const payload: Record<string, unknown> = {};
    if (isNumeric) {
      payload.numeric = Number(values.numeric);
      payload.unit = values.unit || (type === "soil_moisture" ? "%" : "mm");
    }
    if (isCondition) {
      payload.condition = values.condition || "fair";
      payload.severity = Number(values.severity ?? 1);
    }
    if (values.text) payload.text = values.text;

    try {
      await create.mutateAsync({
        observation_type: values.observation_type,
        observed_at: new Date(values.observed_at).toISOString(),
        value: payload,
        notes: values.notes || null,
      });
      toast("Observation enregistrée et horodatée.");
      reset({
        observation_type: "crop_condition",
        observed_at: localNow(),
        condition: "good",
        severity: "1",
        numeric: "",
        text: "",
        notes: "",
      });
      onDone?.();
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate>
      <div className="form-row">
        <div className="field">
          <label htmlFor="obs-type">Type d'observation</label>
          <select id="obs-type" {...register("observation_type")}>
            <option value="crop_condition">État de culture</option>
            <option value="soil_moisture">Humidité du sol</option>
            <option value="rainfall">Pluviométrie observée</option>
            <option value="pest_symptom">Ravageur / symptôme</option>
            <option value="irrigation">Irrigation</option>
            <option value="field_work">Travaux</option>
            <option value="other">Autre</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="obs-date">Date et heure</label>
          <input
            id="obs-date"
            type="datetime-local"
            aria-invalid={Boolean(errors.observed_at)}
            {...register("observed_at")}
          />
          {errors.observed_at ? <span className="error">{errors.observed_at.message}</span> : null}
        </div>
      </div>

      {isNumeric ? (
        <div className="form-row">
          <div className="field">
            <label htmlFor="obs-numeric">Valeur mesurée</label>
            <input
              id="obs-numeric"
              type="number"
              step="0.1"
              min="0"
              inputMode="decimal"
              aria-invalid={Boolean(errors.numeric)}
              {...register("numeric")}
            />
            {errors.numeric ? <span className="error">{errors.numeric.message}</span> : null}
          </div>
          <div className="field">
            <label htmlFor="obs-unit">Unité</label>
            <select id="obs-unit" {...register("unit")}>
              <option value="%">% (humidité du sol)</option>
              <option value="mm">mm (pluie / irrigation)</option>
            </select>
          </div>
        </div>
      ) : null}

      {isCondition ? (
        <div className="form-row">
          <div className="field">
            <label htmlFor="obs-condition">État général</label>
            <select id="obs-condition" {...register("condition")}>
              <option value="good">Bon</option>
              <option value="fair">Moyen</option>
              <option value="bad">Dégradé</option>
              <option value="critical">Critique</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="obs-severity">Sévérité (1 à 5)</label>
            <input
              id="obs-severity"
              type="number"
              min="1"
              max="5"
              step="1"
              {...register("severity")}
            />
            <span className="hint">Sévérité ≥ 3 déclenche une alerte de vérification.</span>
          </div>
        </div>
      ) : null}

      {type === "pest_symptom" || type === "field_work" || type === "other" ? (
        <div className="field">
          <label htmlFor="obs-text">Description</label>
          <input
            id="obs-text"
            type="text"
            maxLength={1000}
            aria-invalid={Boolean(errors.text)}
            placeholder={
              type === "pest_symptom"
                ? "Ex. : chenilles sur jeunes feuilles, 3 plants sur 20"
                : "Ex. : désherbage manuel"
            }
            {...register("text")}
          />
          {errors.text ? <span className="error">{errors.text.message}</span> : null}
        </div>
      ) : null}

      <div className="field">
        <label htmlFor="obs-notes">Commentaire</label>
        <textarea
          id="obs-notes"
          maxLength={2000}
          placeholder="Contexte, méthode de mesure, points de la parcelle…"
          {...register("notes")}
        />
        {errors.notes ? <span className="error">{errors.notes.message}</span> : null}
      </div>

      <button type="submit" className="btn btn-primary btn-block" disabled={isSubmitting}>
        {isSubmitting ? "Enregistrement…" : "Enregistrer l'observation"}
      </button>
      <p className="hint" style={{ marginTop: 8 }}>
        L'observation est horodatée et attribuée à votre compte. Elle reste disponible après
        redémarrage : aucune donnée n'est conservée uniquement dans le navigateur.
      </p>
    </form>
  );
}

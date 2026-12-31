# HealthCareAI (ArogyaSetu AI)

## Fixed Medicine Knowledge Database (`data/medicine_database.csv`)

The backend includes a curated, fixed medicine knowledge CSV at `data/medicine_database.csv` that is loaded at startup and checked **first** (before external sources like `indian_medicine_data.csv`, RxNorm, and openFDA).

### Lookup Priority
1. Search `data/medicine_database.csv` by exact `medicine_id` or `medicine_name` (case-insensitive).
2. If found and `verification_status` is `verified`, return the curated record directly.
3. If found and `verification_status` is `needs_verification`, return it clearly flagged as unverified with a verification warning (never presenting unverified details as confirmed).
4. If not found in the fixed CSV, fall back to the existing external Medicine Knowledge Service sources.

### CSV Columns
| Column | Description |
|---|---|
| `medicine_id` | Unique internal ID (e.g., `MED001`, `MED005`) |
| `medicine_name` | Exact brand/product name |
| `manufacturer` | Verified manufacturer name |
| `active_ingredient` | Active pharmaceutical ingredient(s) |
| `strength` | Strength of each ingredient (e.g., `500mg`) |
| `dosage_form` | Tablet, capsule, syrup, inhaler, etc. |
| `typical_dosage` | General label dosage information (never auto-used for reminders) |
| `how_typically_taken` | General administration instructions from official labeling |
| `usage` | Verified indications / what the medicine is used for |
| `emergency_info` | Official overdose / emergency warning signs |
| `storage_and_handling` | Storage conditions and handling instructions |
| `safety_warnings` | Important precautions and contraindications |
| `source_name` | Authoritative source name (e.g., `DailyMed`, `EMA`, `MedlinePlus`) |
| `source_url` | Direct URL to the authoritative source |
| `verification_status` | `verified` or `needs_verification` |

### How to Add Another Medicine to `data/medicine_database.csv`
1. **Verify the exact product**: Confirm the exact brand name, manufacturer, active ingredient(s), strength, and dosage form using an authoritative source (DailyMed, MedlinePlus, EMA, or official manufacturer product information). Never merge data from different brands or guess missing fields.
2. **Assign the next `medicine_id`**: Add a new row with the next sequential ID (e.g., `MED005`).
3. **Populate verified fields only**:
   - Leave any unavailable field empty rather than guessing.
   - Set `verification_status` to `verified` only if all core identity and clinical fields are confirmed with a valid `source_name` and `source_url`; otherwise set it to `needs_verification`.
4. **Quote values containing commas**: Wrap any field containing commas in double quotes (`"..."`).
5. **Restart the backend**: Restart Uvicorn so `load_fixed_database()` reloads the updated CSV.
6. **Test in Swagger UI**: Open `/docs` and test `GET /medicine-knowledge/fixed/{identifier}` and `POST /medicine-knowledge/search`.

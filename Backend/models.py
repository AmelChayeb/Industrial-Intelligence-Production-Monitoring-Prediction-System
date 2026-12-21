from __future__ import annotations
from datetime import datetime, date as DateType
from typing import Optional
from database import db

# ─────────────────────────────────────────────
# 1. USERS — Authentication & RBAC
# ─────────────────────────────────────────────
class User(db.Model):  # type: ignore[name-defined]
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    # default role in English
    role          = db.Column(db.String(20),  nullable=False, default="assistant")
    is_active     = db.Column(db.Boolean,     default=True)
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)
    last_login    = db.Column(db.DateTime,    nullable=True)

    def __init__(
        self,
        username:      str,
        email:         str,
        password_hash: str,
        role:          str  = "assistant",
        is_active:     bool = True,
    ) -> None:
        self.username      = username
        self.email         = email
        self.password_hash = password_hash
        self.role          = role
        self.is_active     = is_active

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


# ─────────────────────────────────────────────
# 2. PRODUCTION LINES — Reference table
# ─────────────────────────────────────────────
class ProductionLine(db.Model):  # type: ignore[name-defined]
    __tablename__ = "lignes"  # align with existing DB table used by FK
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120))
    category = db.Column(db.String(50))

    trs_records = db.relationship("TRSRecord", backref="line", lazy=True)

    def __init__(
        self,
        code:      str,
        name:      Optional[str] = None,
        category:  Optional[str] = None,
        is_active: bool = True,
    ) -> None:
        self.code      = code
        self.name      = name
        self.category  = category
        self.is_active = is_active

    def __repr__(self) -> str:
        return f"<ProductionLine {self.code}>"


# ─────────────────────────────────────────────
# 3. TRS RECORDS — Core daily data per machine
# ─────────────────────────────────────────────
class TRSRecord(db.Model):  # type: ignore[name-defined]
    __tablename__ = "trs_records"
    id = db.Column(db.Integer, primary_key=True)

    # must point to lignes.id (not production_lines.id)
    ligne_id = db.Column(db.Integer, db.ForeignKey("lignes.id"), nullable=False, index=True)

    date = db.Column(db.Date, nullable=False, index=True)

    # Stop causes (cols 1-10, float hours)
    arret_curatif        = db.Column(db.Float, nullable=True)
    arret_preventif      = db.Column(db.Float, nullable=True)
    arret_programme      = db.Column(db.Float, nullable=True)
    arret_steg           = db.Column(db.Float, nullable=True)
    arret_manque_semoule = db.Column(db.Float, nullable=True)
    arret_manque_silos   = db.Column(db.Float, nullable=True)
    arret_chang_format   = db.Column(db.Float, nullable=True)
    arret_affutage       = db.Column(db.Float, nullable=True)
    arret_reg_papillon   = db.Column(db.Float, nullable=True)
    arret_nettoyage      = db.Column(db.Float, nullable=True)

    # Production info (cols 11-19)
    article             = db.Column(db.String(100), nullable=True)
    prod_par_heure      = db.Column(db.Float, nullable=True)
    production_standard = db.Column(db.Float, nullable=True)
    temps_arret         = db.Column(db.Float, nullable=True)
    heure_de_prod       = db.Column(db.Float, nullable=True)
    production_jour     = db.Column(db.Float, nullable=True)
    taux_realisation    = db.Column(db.Float, nullable=True)

    # TRS daily (cols 20-25)
    temps_cycle          = db.Column(db.Float, nullable=True)
    temps_utile          = db.Column(db.Float, nullable=True)
    temps_ouverture      = db.Column(db.Float, nullable=True)
    temps_arret_planifie = db.Column(db.Float, nullable=True)
    temps_prod_planifie  = db.Column(db.Float, nullable=True)
    trs_jour             = db.Column(db.Float, nullable=True)

    # TRS cumulative (cols 26-28)
    temps_utile_cumul = db.Column(db.Float, nullable=True)
    temps_prod_cumul  = db.Column(db.Float, nullable=True)
    trs_cumul         = db.Column(db.Float, nullable=True)

    # Maintenance curative (cols 29-32)
    arrets_curative_jour  = db.Column(db.Float, nullable=True)
    taux_curative_jour    = db.Column(db.Float, nullable=True)
    arrets_curative_cumul = db.Column(db.Float, nullable=True)
    taux_curative_cumul   = db.Column(db.Float, nullable=True)

    # Maintenance preventive (cols 33-36)
    arrets_preventif_jour  = db.Column(db.Float, nullable=True)
    taux_preventif_jour    = db.Column(db.Float, nullable=True)
    arrets_preventif_cumul = db.Column(db.Float, nullable=True)
    taux_preventif_cumul   = db.Column(db.Float, nullable=True)

    import_id  = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("ligne_id", "date", name="uq_ligne_date"),
    )

    def __init__(
        self,
        ligne_id:             int,
        date:                 DateType,
        import_id:            Optional[int]   = None,
        article:              Optional[str]   = None,
        prod_par_heure:       Optional[float] = None,
        production_standard:  Optional[float] = None,
        temps_arret:          Optional[float] = None,
        heure_de_prod:        Optional[float] = None,
        production_jour:      Optional[float] = None,
        taux_realisation:     Optional[float] = None,
        arret_curatif:        Optional[float] = None,
        arret_preventif:      Optional[float] = None,
        arret_programme:      Optional[float] = None,
        arret_steg:           Optional[float] = None,
        arret_manque_semoule: Optional[float] = None,
        arret_manque_silos:   Optional[float] = None,
        arret_chang_format:   Optional[float] = None,
        arret_affutage:       Optional[float] = None,
        arret_reg_papillon:   Optional[float] = None,
        arret_nettoyage:      Optional[float] = None,
        temps_cycle:          Optional[float] = None,
        temps_utile:          Optional[float] = None,
        temps_ouverture:      Optional[float] = None,
        temps_arret_planifie: Optional[float] = None,
        temps_prod_planifie:  Optional[float] = None,
        trs_jour:             Optional[float] = None,
        temps_utile_cumul:    Optional[float] = None,
        temps_prod_cumul:     Optional[float] = None,
        trs_cumul:            Optional[float] = None,
        arrets_curative_jour:  Optional[float] = None,
        taux_curative_jour:    Optional[float] = None,
        arrets_curative_cumul: Optional[float] = None,
        taux_curative_cumul:   Optional[float] = None,
        arrets_preventif_jour:  Optional[float] = None,
        taux_preventif_jour:    Optional[float] = None,
        arrets_preventif_cumul: Optional[float] = None,
        taux_preventif_cumul:   Optional[float] = None,
    ) -> None:
        self.ligne_id              = ligne_id
        self.date                  = date
        self.import_id             = import_id
        self.source_import_id      = import_id
        self.article               = article
        self.prod_par_heure        = prod_par_heure
        self.production_standard   = production_standard
        self.temps_arret           = temps_arret
        self.heure_de_prod         = heure_de_prod
        self.production_jour       = production_jour
        self.taux_realisation      = taux_realisation
        self.arret_curatif         = arret_curatif
        self.arret_preventif       = arret_preventif
        self.arret_programme       = arret_programme
        self.arret_steg            = arret_steg
        self.arret_manque_semoule  = arret_manque_semoule
        self.arret_manque_silos    = arret_manque_silos
        self.arret_chang_format    = arret_chang_format
        self.arret_affutage        = arret_affutage
        self.arret_reg_papillon    = arret_reg_papillon
        self.arret_nettoyage       = arret_nettoyage
        self.temps_cycle           = temps_cycle
        self.temps_utile           = temps_utile
        self.temps_ouverture       = temps_ouverture
        self.temps_arret_planifie  = temps_arret_planifie
        self.temps_prod_planifie   = temps_prod_planifie
        self.trs_jour              = trs_jour
        self.temps_utile_cumul     = temps_utile_cumul
        self.temps_prod_cumul      = temps_prod_cumul
        self.trs_cumul             = trs_cumul
        self.arrets_curative_jour  = arrets_curative_jour
        self.taux_curative_jour    = taux_curative_jour
        self.arrets_curative_cumul = arrets_curative_cumul
        self.taux_curative_cumul   = taux_curative_cumul
        self.arrets_preventif_jour  = arrets_preventif_jour
        self.taux_preventif_jour    = taux_preventif_jour
        self.arrets_preventif_cumul = arrets_preventif_cumul
        self.taux_preventif_cumul   = taux_preventif_cumul

    def __repr__(self) -> str:
        return f"<TRSRecord line={self.ligne_id} date={self.date} trs={self.trs_jour}>"


# ─────────────────────────────────────────────
# 4. DAILY AGGREGATE — "lignes PROD" summary
# ─────────────────────────────────────────────
class DailyAggregate(db.Model):  # type: ignore[name-defined]
    __tablename__ = "daily_aggregates"

    id                  = db.Column(db.Integer, primary_key=True)
    date                = db.Column(db.Date,  nullable=False, unique=True)
    production_standard = db.Column(db.Float, nullable=True)
    production_jour     = db.Column(db.Float, nullable=True)
    taux_realisation    = db.Column(db.Float, nullable=True)
    trs_jour            = db.Column(db.Float, nullable=True)
    trs_cumul           = db.Column(db.Float, nullable=True)
    temps_utile_cumul   = db.Column(db.Float, nullable=True)
    temps_prod_cumul    = db.Column(db.Float, nullable=True)
    source_import_id    = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at          = db.Column(db.DateTime, default=datetime.utcnow)

    def __init__(
        self,
        date:                DateType,
        production_standard: Optional[float] = None,
        production_jour:     Optional[float] = None,
        taux_realisation:    Optional[float] = None,
        trs_jour:            Optional[float] = None,
        trs_cumul:           Optional[float] = None,
        temps_utile_cumul:   Optional[float] = None,
        temps_prod_cumul:    Optional[float] = None,
    ) -> None:
        self.date                = date
        self.production_standard = production_standard
        self.production_jour     = production_jour
        self.taux_realisation    = taux_realisation
        self.trs_jour            = trs_jour
        self.trs_cumul           = trs_cumul
        self.temps_utile_cumul   = temps_utile_cumul
        self.temps_prod_cumul    = temps_prod_cumul

    def __repr__(self) -> str:
        return f"<DailyAggregate date={self.date} trs={self.trs_jour}>"


class TRSObjectif(db.Model):  # type: ignore[name-defined]
    __tablename__ = "trs_objectif"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True, index=True)
    production_jour = db.Column(db.Float, nullable=True)
    objectif_jour = db.Column(db.Float, nullable=True)
    realisation_prod_vs_budjet_jour = db.Column(db.Float, nullable=True)
    realisation_prod_vs_budjet_cumule = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __init__(
        self,
        date: DateType,
        production_jour: Optional[float] = None,
        objectif_jour: Optional[float] = None,
        realisation_prod_vs_budjet_jour: Optional[float] = None,
        realisation_prod_vs_budjet_cumule: Optional[float] = None,
    ) -> None:
        self.date = date
        self.production_jour = production_jour
        self.objectif_jour = objectif_jour
        self.realisation_prod_vs_budjet_jour = realisation_prod_vs_budjet_jour
        self.realisation_prod_vs_budjet_cumule = realisation_prod_vs_budjet_cumule

    def __repr__(self) -> str:
        return f"<TRSObjectif date={self.date} obj={self.objectif_jour}>"


# ─────────────────────────────────────────────
# 5. IMPORT HISTORY — Track every Excel upload
# ─────────────────────────────────────────────
class ImportHistory(db.Model):  # type: ignore[name-defined]
    __tablename__ = "import_history"

    id            = db.Column(db.Integer,     primary_key=True)
    filename      = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=True)
    file_hash     = db.Column(db.String(64), nullable=True, index=True)
    department    = db.Column(db.String(80), nullable=True, index=True)
    raw_section   = db.Column(db.String(80), nullable=True, index=True)
    raw_path      = db.Column(db.Text, nullable=True)
    sheet_name    = db.Column(db.String(50),  nullable=True)
    rows_inserted = db.Column(db.Integer,     default=0)
    rows_skipped  = db.Column(db.Integer,     default=0)
    status        = db.Column(db.String(20),  default="success")
    error_message = db.Column(db.Text,        nullable=True)
    processed_outputs = db.Column(db.JSON, nullable=True)
    validation_report = db.Column(db.JSON, nullable=True)
    replaced_by_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)
    imported_by   = db.Column(db.Integer,     db.ForeignKey("users.id"), nullable=True)
    imported_at   = db.Column(db.DateTime,    default=datetime.utcnow)
    uploaded_by   = db.Column(db.Integer,     db.ForeignKey("users.id"), nullable=True)
    uploaded_at   = db.Column(db.DateTime,    default=datetime.utcnow)

    trs_records = db.relationship("TRSRecord", foreign_keys="TRSRecord.import_id", backref="import_record", lazy=True)

    def __init__(
        self,
        filename:    str,
        sheet_name:  Optional[str] = None,
        status:      str = "processing",
        imported_by: Optional[int] = None,
        stored_filename: Optional[str] = None,
        file_hash: Optional[str] = None,
        department: Optional[str] = None,
        raw_section: Optional[str] = None,
        raw_path: Optional[str] = None,
    ) -> None:
        self.filename        = filename
        self.stored_filename = stored_filename
        self.file_hash       = file_hash
        self.department      = department or sheet_name
        self.raw_section     = raw_section or sheet_name
        self.raw_path        = raw_path
        self.sheet_name      = sheet_name or raw_section
        self.status          = status
        self.imported_by     = imported_by
        self.uploaded_by     = imported_by

    def __repr__(self) -> str:
        return f"<ImportHistory {self.filename} — {self.rows_inserted} rows>"


# ─────────────────────────────────────────────
# 6. AUDIT LOGS — Immutable action trail
# ─────────────────────────────────────────────
class AuditLog(db.Model):  # type: ignore[name-defined]
    __tablename__ = "audit_logs"

    id          = db.Column(db.Integer,    primary_key=True)
    user_id     = db.Column(db.Integer,    db.ForeignKey("users.id"), nullable=True)
    action      = db.Column(db.String(50), nullable=False)
    resource    = db.Column(db.String(50), nullable=True)
    resource_id = db.Column(db.Integer,    nullable=True)
    details     = db.Column(db.Text,       nullable=True)
    ip_address  = db.Column(db.String(45), nullable=True)
    timestamp   = db.Column(db.DateTime,   default=datetime.utcnow, nullable=False)

    def __init__(
        self,
        action:      str,
        user_id:     Optional[int] = None,
        resource:    Optional[str] = None,
        resource_id: Optional[int] = None,
        details:     Optional[str] = None,
        ip_address:  Optional[str] = None,
    ) -> None:
        self.action      = action
        self.user_id     = user_id
        self.resource    = resource
        self.resource_id = resource_id
        self.details     = details
        self.ip_address  = ip_address

    def __repr__(self) -> str:
        return f"<AuditLog user={self.user_id} action={self.action} at={self.timestamp}>"


# ─────────────────────────────────────────────
# 7. DECHETS DAILY — Aggregated waste per day/machine
# ─────────────────────────────────────────────
class DechetsDaily(db.Model):  # type: ignore[name-defined]
    __tablename__ = "dechets_daily"

    id            = db.Column(db.Integer, primary_key=True)
    date_dechet   = db.Column(db.Date,   nullable=False, index=True)
    machine       = db.Column(db.String(50),  nullable=False, index=True)
    code_dechet   = db.Column(db.String(50),  nullable=False)
    nature_dechet = db.Column(db.String(100), nullable=True)
    libelle_dechet = db.Column(db.String(255), nullable=True)
    departement   = db.Column(db.String(100), nullable=True)
    quantite_kg   = db.Column(db.Float,       nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)

    def __init__(
        self,
        date_dechet:   DateType,
        machine:       str,
        code_dechet:   str,
        nature_dechet: Optional[str]  = None,
        libelle_dechet: Optional[str] = None,
        departement:   Optional[str]  = None,
        quantite_kg:   Optional[float] = None,
    ) -> None:
        self.date_dechet   = date_dechet
        self.machine       = machine
        self.code_dechet   = code_dechet
        self.nature_dechet = nature_dechet
        self.libelle_dechet = libelle_dechet
        self.departement   = departement
        self.quantite_kg   = quantite_kg

    def __repr__(self) -> str:
        return f"<DechetsDaily date={self.date_dechet} machine={self.machine} code={self.code_dechet} kg={self.quantite_kg}>"


# ─────────────────────────────────────────────
# 8. RECLAMATIONS — Decision reports / non-conformities
# ─────────────────────────────────────────────
class DechetQuantity(db.Model):  # type: ignore[name-defined]
    __tablename__ = "dechet_quantity"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=True, index=True)
    nature_dechet = db.Column(db.String(100), nullable=False, index=True)
    quantity_cumul = db.Column(db.Float, nullable=True)
    month_1 = db.Column(db.Float, nullable=True)
    month_2 = db.Column(db.Float, nullable=True)
    month_3 = db.Column(db.Float, nullable=True)
    month_4 = db.Column(db.Float, nullable=True)
    month_5 = db.Column(db.Float, nullable=True)
    month_6 = db.Column(db.Float, nullable=True)
    month_7 = db.Column(db.Float, nullable=True)
    month_8 = db.Column(db.Float, nullable=True)
    month_9 = db.Column(db.Float, nullable=True)
    month_10 = db.Column(db.Float, nullable=True)
    month_11 = db.Column(db.Float, nullable=True)
    month_12 = db.Column(db.Float, nullable=True)
    totale = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("nature_dechet", name="uq_dechet_quantity_nature"),
    )


class DechetKpi2026(db.Model):  # type: ignore[name-defined]
    __tablename__ = "dechet_kpi_2026"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=True, index=True)
    nature_dechet = db.Column(db.String(100), nullable=False, index=True)
    cible = db.Column(db.Float, nullable=True)
    taux_dechets_cumule = db.Column(db.Float, nullable=True)
    month_1 = db.Column(db.Float, nullable=True)
    month_2 = db.Column(db.Float, nullable=True)
    month_3 = db.Column(db.Float, nullable=True)
    month_4 = db.Column(db.Float, nullable=True)
    month_5 = db.Column(db.Float, nullable=True)
    month_6 = db.Column(db.Float, nullable=True)
    month_7 = db.Column(db.Float, nullable=True)
    month_8 = db.Column(db.Float, nullable=True)
    month_9 = db.Column(db.Float, nullable=True)
    month_10 = db.Column(db.Float, nullable=True)
    month_11 = db.Column(db.Float, nullable=True)
    month_12 = db.Column(db.Float, nullable=True)
    evolution_taux_nonqualite_vs_cible = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("nature_dechet", name="uq_dechet_kpi_2026_nature"),
    )


# ─────────────────────────────────────────────
# 7bis. Factory waste monthly rate/KPI report
# ─────────────────────────────────────────────
class UsineDechetTaux(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_dechet_taux"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=True, index=True)
    nature_dechet = db.Column(db.String(100), nullable=False, index=True)
    cumul_n_moins_1 = db.Column(db.Float, nullable=True)
    cible = db.Column(db.Float, nullable=True)
    cumul = db.Column(db.Float, nullable=True)
    month_1 = db.Column(db.Float, nullable=True)
    month_2 = db.Column(db.Float, nullable=True)
    month_3 = db.Column(db.Float, nullable=True)
    month_4 = db.Column(db.Float, nullable=True)
    month_5 = db.Column(db.Float, nullable=True)
    month_6 = db.Column(db.Float, nullable=True)
    month_7 = db.Column(db.Float, nullable=True)
    month_8 = db.Column(db.Float, nullable=True)
    month_9 = db.Column(db.Float, nullable=True)
    month_10 = db.Column(db.Float, nullable=True)
    month_11 = db.Column(db.Float, nullable=True)
    month_12 = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("year", "nature_dechet", name="uq_usine_dechet_taux_year_nature"),
    )


class UsineDechetKpi(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_dechet_kpi"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=True, index=True)
    year_precedent = db.Column(db.Integer, nullable=True)
    nature_dechet = db.Column(db.String(100), nullable=False, index=True)
    cumul_n_moins_1 = db.Column(db.Float, nullable=True)
    cible_n = db.Column(db.Float, nullable=True)
    cumul_n = db.Column(db.Float, nullable=True)
    evolution_vs_cible = db.Column(db.Float, nullable=True)
    evolution_vs_annee_precedente = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("year", "nature_dechet", name="uq_usine_dechet_kpi_year_nature"),
    )


class UsineProduction(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_production"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    indicateur = db.Column(db.String(80), nullable=True, index=True)
    cumul_annee = db.Column(db.Float, nullable=True)
    cible = db.Column(db.Float, nullable=True)
    month_1 = db.Column(db.Float, nullable=True)
    month_2 = db.Column(db.Float, nullable=True)
    month_3 = db.Column(db.Float, nullable=True)
    month_4 = db.Column(db.Float, nullable=True)
    month_5 = db.Column(db.Float, nullable=True)
    month_6 = db.Column(db.Float, nullable=True)
    month_7 = db.Column(db.Float, nullable=True)
    month_8 = db.Column(db.Float, nullable=True)
    month_9 = db.Column(db.Float, nullable=True)
    month_10 = db.Column(db.Float, nullable=True)
    month_11 = db.Column(db.Float, nullable=True)
    month_12 = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("year", "indicateur", name="uq_usine_production_year_indicateur"),
    )


class UsineDechetParJour(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_dechet_par_jour"

    id = db.Column(db.Integer, primary_key=True)
    annee = db.Column(db.Integer, nullable=True, index=True)
    mois = db.Column(db.Integer, nullable=True, index=True)
    jour = db.Column(db.Integer, nullable=True)
    date_dechet = db.Column(db.Date, nullable=True, index=True)
    code_article = db.Column(db.String(50), nullable=True)
    designation_article = db.Column(db.String(255), nullable=True)
    quantite = db.Column(db.Float, nullable=True)
    poste_de_charge = db.Column(db.String(50), nullable=True, index=True)
    nature_dechet = db.Column(db.String(100), nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────
# 7ter. Stock levels and coverage snapshot
# ─────────────────────────────────────────────
class UsineStockADate(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_stock_a_date"

    id = db.Column(db.Integer, primary_key=True)
    date_stock = db.Column(db.Date, nullable=True, index=True)
    nature_produit = db.Column(db.String(50), nullable=False, index=True)
    qtite_stock_a_date = db.Column(db.Float, nullable=True)
    nombre_jour_couverture = db.Column(db.Float, nullable=True)
    nombre_articles_rupture_stock = db.Column(db.Float, nullable=True)
    nombre_articles_en_production = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date_stock", "nature_produit", name="uq_usine_stock_a_date_date_produit"),
    )


class UsineStockKpi(db.Model):  # type: ignore[name-defined]
    __tablename__ = "usine_stock_kpi"

    id = db.Column(db.Integer, primary_key=True)
    date_stock = db.Column(db.Date, nullable=True, index=True)
    indicateur = db.Column(db.String(120), nullable=False, index=True)
    valeur = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date_stock", "indicateur", name="uq_usine_stock_kpi_date_indicateur"),
    )


class Reclamation(db.Model):  # type: ignore[name-defined]
    __tablename__ = "reclamations"

    id = db.Column(db.Integer, primary_key=True)
    rd_no = db.Column(db.Text, nullable=True)
    detection_datetime = db.Column(db.Text, nullable=True)
    article = db.Column(db.Text, nullable=True)
    category = db.Column(db.Text, nullable=True)
    lot_df_heure_chargement_silo = db.Column(db.Text, nullable=True)
    ligne = db.Column(db.Text, nullable=True)
    silo_etage = db.Column(db.Text, nullable=True)
    etape_process = db.Column(db.Text, nullable=True)
    quantite = db.Column(db.Text, nullable=True)
    defaut_qualite = db.Column(db.Text, nullable=True)
    observations = db.Column(db.Text, nullable=True)
    cause_nc = db.Column(db.Text, nullable=True)
    responsable_decision_correction = db.Column(db.Text, nullable=True)
    decision_correction = db.Column(db.Text, nullable=True)
    date_correction = db.Column(db.Text, nullable=True)
    application_oui_non = db.Column(db.Text, nullable=True)
    efficacite_oui_non = db.Column(db.Text, nullable=True)
    source_file = db.Column(db.Text, nullable=True)
    source_sheet = db.Column(db.Text, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __init__(
        self,
        rd_no: Optional[str] = None,
        detection_datetime: Optional[str] = None,
        article: Optional[str] = None,
        category: Optional[str] = None,
        lot_df_heure_chargement_silo: Optional[str] = None,
        ligne: Optional[str] = None,
        silo_etage: Optional[str] = None,
        etape_process: Optional[str] = None,
        quantite: Optional[str] = None,
        defaut_qualite: Optional[str] = None,
        observations: Optional[str] = None,
        cause_nc: Optional[str] = None,
        responsable_decision_correction: Optional[str] = None,
        decision_correction: Optional[str] = None,
        date_correction: Optional[str] = None,
        application_oui_non: Optional[str] = None,
        efficacite_oui_non: Optional[str] = None,
        source_file: Optional[str] = None,
        source_sheet: Optional[str] = None,
    ) -> None:
        self.rd_no = rd_no
        self.detection_datetime = detection_datetime
        self.article = article
        self.category = category
        self.lot_df_heure_chargement_silo = lot_df_heure_chargement_silo
        self.ligne = ligne
        self.silo_etage = silo_etage
        self.etape_process = etape_process
        self.quantite = quantite
        self.defaut_qualite = defaut_qualite
        self.observations = observations
        self.cause_nc = cause_nc
        self.responsable_decision_correction = responsable_decision_correction
        self.decision_correction = decision_correction
        self.date_correction = date_correction
        self.application_oui_non = application_oui_non
        self.efficacite_oui_non = efficacite_oui_non
        self.source_file = source_file
        self.source_sheet = source_sheet

    def __repr__(self) -> str:
        return f"<Reclamation rd_no={self.rd_no} article={self.article}>"


class EmpReclamation(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_reclamation"

    id = db.Column(db.Integer, primary_key=True)
    reclamation_no = db.Column(db.Text, nullable=True, index=True)
    client = db.Column(db.Text, nullable=True)
    date_reclamation = db.Column(db.Date, nullable=True, index=True)
    nature_reclamation = db.Column(db.Text, nullable=True)
    machine = db.Column(db.Text, nullable=True)
    conducteur = db.Column(db.Text, nullable=True)
    article = db.Column(db.Text, nullable=True)
    type_reclamation = db.Column(db.Text, nullable=True)
    nbr_action = db.Column(db.Text, nullable=True)
    traitee = db.Column(db.Text, nullable=True)
    site = db.Column(db.Text, nullable=True)
    produit = db.Column(db.Text, nullable=True)
    analyse = db.Column(db.Text, nullable=True)
    contact_client_adresse_client_pw = db.Column(db.Text, nullable=True)
    source_file = db.Column(db.Text, nullable=True)
    source_sheet = db.Column(db.Text, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<EmpReclamation no={self.reclamation_no} client={self.client}>"


class EmpTRSRecord(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_trs_records"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.Text, nullable=True, index=True)
    temps_de_cycle = db.Column(db.Float, nullable=True)
    quantite_produite = db.Column(db.Float, nullable=True)
    cumul = db.Column(db.Float, nullable=True)
    objectif = db.Column(db.Float, nullable=True)
    temps_utile = db.Column(db.Float, nullable=True)
    temps_production_planifie = db.Column(db.Float, nullable=True)
    trs_jour = db.Column(db.Float, nullable=True)
    temps_utile_cumule = db.Column(db.Float, nullable=True)
    temps_production_planifie_cumule = db.Column(db.Float, nullable=True)
    trs_cumule = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpTRSCumuleMois(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_trs_cumule_mois"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=True, index=True)
    ligne = db.Column(db.Text, nullable=True, index=True)
    temps_utile_cumule = db.Column(db.Float, nullable=True)
    temps_production_planifie_cumule = db.Column(db.Float, nullable=True)
    trs_cumule = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpDailyAggregate(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_daily_aggregate"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    type_production = db.Column(db.Text, nullable=True, index=True)
    trs_jour = db.Column(db.Float, nullable=True)
    trs_cumul_mois = db.Column(db.Float, nullable=True)
    objectif = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpQuantity(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_quantity"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Text, nullable=True, index=True)
    poste = db.Column(db.Text, nullable=True, index=True)
    machine = db.Column(db.Text, nullable=True, index=True)
    conducteur = db.Column(db.Text, nullable=True)
    quantite_kg = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpDechetNettoyage(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_dechet_nettoyage"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    annee = db.Column(db.Integer, nullable=True, index=True)
    mois = db.Column(db.Integer, nullable=True, index=True)
    jour = db.Column(db.Integer, nullable=True)
    code_article = db.Column(db.Text, nullable=True, index=True)
    designation_article = db.Column(db.Text, nullable=True)
    quantite = db.Column(db.Float, nullable=True)
    poste_de_charge = db.Column(db.Text, nullable=True, index=True)
    nature_dechet = db.Column(db.Text, nullable=True, index=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpDechetNettoyageKpi(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_dechet_nettoyage_kpi"

    id = db.Column(db.Integer, primary_key=True)
    mois = db.Column(db.Text, nullable=True, index=True)
    dechets_kg = db.Column(db.Float, nullable=True)
    realisation_kg = db.Column(db.Float, nullable=True)
    taux_dechets_nettoyage = db.Column(db.Float, nullable=True)
    taux_dechets_cible = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpDechetPpcast(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_dechetppcast"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    mois = db.Column(db.Integer, nullable=True, index=True)
    conducteur = db.Column(db.Text, nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    dechets_ppc_pct = db.Column(db.Float, nullable=True)
    dechets_pe_pct = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmpObjectif(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_objectif"

    id = db.Column(db.Integer, primary_key=True)
    annee = db.Column(db.Integer, nullable=False, index=True)
    mois = db.Column(db.Integer, nullable=False, index=True)
    realisation_kg = db.Column(db.Float, nullable=True)
    objectif_kg = db.Column(db.Float, nullable=True)
    taux_realisation = db.Column(db.Float, nullable=True)
    objectif_par_jour_kg = db.Column(db.Float, nullable=True)
    nbr_jours_mois = db.Column(db.Integer, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("annee", "mois", name="uq_emp_objectif_annee_mois"),
    )

    def __repr__(self) -> str:
        return f"<EmpObjectif mois={self.mois} objectif_kg={self.objectif_kg}>"


class EmpPatesTrsRecord(db.Model):  # type: ignore[name-defined]
    __tablename__ = "emp_pates_trs_records"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.Text, nullable=False, index=True)
    prod = db.Column(db.Float, nullable=True)
    prod_heure = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date", "ligne", name="uq_emp_pates_trs_records_date_ligne"),
    )


class TRSTypeSummary(db.Model):  # type: ignore[name-defined]
    __tablename__ = "trs_type_summary"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    type_production = db.Column(db.String(50), nullable=False)
    temps_utile = db.Column(db.Float, nullable=True)
    temps_prod_planifie = db.Column(db.Float, nullable=True)
    trs_jour = db.Column(db.Float, nullable=True)
    temps_utile_cumul = db.Column(db.Float, nullable=True)
    temps_prod_planifie_cumul = db.Column(db.Float, nullable=True)
    trs_cumul = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date", "type_production", name="uq_date_type_production"),
    )

    def __init__(
        self,
        date: DateType,
        type_production: str,
        temps_utile: Optional[float] = None,
        temps_prod_planifie: Optional[float] = None,
        trs_jour: Optional[float] = None,
        temps_utile_cumul: Optional[float] = None,
        temps_prod_planifie_cumul: Optional[float] = None,
        trs_cumul: Optional[float] = None,
    ) -> None:
        self.date = date
        self.type_production = type_production
        self.temps_utile = temps_utile
        self.temps_prod_planifie = temps_prod_planifie
        self.trs_jour = trs_jour
        self.temps_utile_cumul = temps_utile_cumul
        self.temps_prod_planifie_cumul = temps_prod_planifie_cumul
        self.trs_cumul = trs_cumul


class PatesSpeciales(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    section = db.Column(db.String(50), nullable=True, index=True)
    poste = db.Column(db.String(100), nullable=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    total_ligne = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesDechetHumide(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_dechet_humide"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    type_dechet = db.Column(db.String(50), nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    taux_dechet_par_ligne = db.Column(db.Float, nullable=True)
    taux_dechet_cumul = db.Column(db.Float, nullable=True)
    cumul_mois = db.Column(db.Float, nullable=True)
    cible = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesDechetSec(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_dechet_sec"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    taux_dechet_par_ligne = db.Column(db.Float, nullable=True)
    taux_dechet_cumul = db.Column(db.Float, nullable=True)
    cumul_mois = db.Column(db.Float, nullable=True)
    cible = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesDechetPpcast(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_dechet_ppcast"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    taux_dechet_par_type = db.Column(db.Float, nullable=True)
    taux_dechet_cumul = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesDechetNonQualite(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_dechet_non_qualite"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    quantite = db.Column(db.Float, nullable=True)
    taux_dechet_par_type = db.Column(db.Float, nullable=True)
    taux_dechet_cumul = db.Column(db.Float, nullable=True)
    cumul_mois = db.Column(db.Float, nullable=True)
    cible = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (
        db.UniqueConstraint("source_import_id", "source_row", name="uq_pates_speciales_dechet_non_qualite_src"),
    )


class PatesSpecialesProduction(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_production"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=True, index=True)
    temps_de_production_planifie = db.Column(db.Float, nullable=True)
    production_planifie = db.Column(db.Float, nullable=True)
    realisation_par_jour = db.Column(db.Float, nullable=True)
    taux_de_realisation_planning_de_fabrication = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesTrsJourProd(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_trs_jour_prod"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=False, index=True)
    temps_utile = db.Column(db.Float, nullable=True)
    temps_ouverture = db.Column(db.Float, nullable=True)
    temps_arrets_planifies = db.Column(db.Float, nullable=True)
    temps_production_planifie = db.Column(db.Float, nullable=True)
    trs_jour = db.Column(db.Float, nullable=True)
    temps_utile_cumul_mois = db.Column(db.Float, nullable=True)
    temps_ouverture_cumul_mois = db.Column(db.Float, nullable=True)
    temps_arrets_planifies_cumul_mois = db.Column(db.Float, nullable=True)
    temps_production_planifie_cumul_mois = db.Column(db.Float, nullable=True)
    trs_cumul_mois = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date", "ligne", name="uq_pates_speciales_trs_jour_prod_date_ligne"),
    )


class PatesSpecialesTrsJourEmpaquetage(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_trs_jour_empaquetage"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    ligne = db.Column(db.String(100), nullable=False, index=True)
    temps_utile = db.Column(db.Float, nullable=True)
    temps_ouverture = db.Column(db.Float, nullable=True)
    temps_arrets_planifies = db.Column(db.Float, nullable=True)
    temps_production_planifie = db.Column(db.Float, nullable=True)
    trs_jour = db.Column(db.Float, nullable=True)
    temps_utile_cumul_mois = db.Column(db.Float, nullable=True)
    temps_ouverture_cumul_mois = db.Column(db.Float, nullable=True)
    temps_arrets_planifies_cumul_mois = db.Column(db.Float, nullable=True)
    temps_production_planifie_cumul_mois = db.Column(db.Float, nullable=True)
    trs_cumul_mois = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date", "ligne", name="uq_pates_speciales_trs_jour_emp_date_ligne"),
    )


class PatesSpecialesTrsSummary(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_trs_summary"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    partie = db.Column(db.String(50), nullable=False, index=True)
    famille = db.Column(db.String(100), nullable=False, index=True)
    trs_jour = db.Column(db.Float, nullable=True)
    trs_cumul_mois = db.Column(db.Float, nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("date", "partie", "famille", name="uq_pates_speciales_trs_summary_date_partie_famille"),
    )


class PatesSpecialesAmelioration(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_amelioration"

    id        = db.Column(db.Integer, primary_key=True)
    numero    = db.Column(db.String(80), nullable=True, index=True)
    sujet     = db.Column(db.Text,    nullable=True)
    objectif  = db.Column(db.Text,    nullable=True)
    detail    = db.Column(db.Text,    nullable=True)
    etat      = db.Column(db.String(100), nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesSuivieNonConfirmites(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_suivie_nonconfirmites"

    id        = db.Column(db.Integer, primary_key=True)
    numero    = db.Column(db.String(80), nullable=True, index=True)
    mois      = db.Column(db.String(50),  nullable=True, index=True)
    interne   = db.Column(db.Boolean,     nullable=True)
    externe   = db.Column(db.Boolean,     nullable=True)
    produit   = db.Column(db.String(100), nullable=True, index=True)
    sujet     = db.Column(db.Text,        nullable=True)
    decision  = db.Column(db.Text,        nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PatesSpecialesQteDeclareParJour(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_qte_declare_par_jour"

    id               = db.Column(db.Integer, primary_key=True)
    date             = db.Column(db.Date,        nullable=False, index=True)
    annee            = db.Column(db.Integer,     nullable=True)
    mois             = db.Column(db.Integer,     nullable=True)
    jour             = db.Column(db.Integer,     nullable=True)
    article          = db.Column(db.String(50),  nullable=True, index=True)
    designation      = db.Column(db.String(200), nullable=True)
    qte_declare      = db.Column(db.Float,       nullable=True)
    no_of            = db.Column(db.String(50),  nullable=True)
    date_suivi       = db.Column(db.String(50),  nullable=True)
    s1               = db.Column(db.String(50),  nullable=True)
    s2               = db.Column(db.String(50),  nullable=True)
    s3               = db.Column(db.String(50),  nullable=True)
    s4               = db.Column(db.String(50),  nullable=True)
    s5               = db.Column(db.String(50),  nullable=True)
    categorie        = db.Column(db.String(20),  nullable=True, index=True)
    categorie_produit = db.Column(db.String(50), nullable=True, index=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row       = db.Column(db.Integer,     nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("source_import_id", "source_row", name="uq_pates_speciales_qte_declare_par_jour_src"),
    )


class PatesSpecialesArrets(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_arrets"

    id                   = db.Column(db.Integer, primary_key=True)
    # New pivot format (dedicated suivi arrêts file)
    cause                = db.Column(db.String(200), nullable=True, index=True)
    machine              = db.Column(db.String(100), nullable=True, index=True)
    minutes_arret        = db.Column(db.Float,        nullable=True)
    total_minutes        = db.Column(db.Float,        nullable=True)
    pct_arret            = db.Column(db.Float,        nullable=True)
    # Legacy columns (old format from indicateurs workbook — kept nullable)
    date                 = db.Column(db.Date,         nullable=True, index=True)
    ligne                = db.Column(db.String(100),  nullable=True, index=True)
    temps_hors_programme = db.Column(db.Float,         nullable=True)
    temps_curatif        = db.Column(db.Float,         nullable=True)
    temps_preventif      = db.Column(db.Float,         nullable=True)
    taux_curatif         = db.Column(db.Float,         nullable=True)
    taux_preventif       = db.Column(db.Float,         nullable=True)
    source_import_id     = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row           = db.Column(db.Integer, nullable=True)
    created_at           = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (
        db.UniqueConstraint("source_import_id", "source_row", name="uq_pates_speciales_arrets_src"),
    )


class PatesSpecialesObjectif(db.Model):  # type: ignore[name-defined]
    __tablename__ = "pates_speciales_objectif"

    id               = db.Column(db.Integer, primary_key=True)
    mois_num         = db.Column(db.Integer,      nullable=True, index=True)
    mois_nom         = db.Column(db.String(50),   nullable=True)
    lasagne          = db.Column(db.Float,         nullable=True)
    nouasser         = db.Column(db.Float,         nullable=True)
    cannellouni      = db.Column(db.Float,         nullable=True)
    tag_1            = db.Column(db.Float,         nullable=True)
    tag_2            = db.Column(db.Float,         nullable=True)
    hllalem          = db.Column(db.Float,         nullable=True)
    total_ps         = db.Column(db.Float,         nullable=True)
    total_general    = db.Column(db.Float,         nullable=True)
    realisation      = db.Column(db.Float,         nullable=True)
    manque_objectif  = db.Column(db.Float,         nullable=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True)
    source_row       = db.Column(db.Integer, nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)


class DashboardAlert(db.Model):  # type: ignore[name-defined]
    __tablename__ = "dashboard_alerts"

    id = db.Column(db.Integer, primary_key=True)
    source_import_id = db.Column(db.Integer, db.ForeignKey("import_history.id"), nullable=True, index=True)
    department = db.Column(db.String(80), nullable=True, index=True)
    alert_type = db.Column(db.String(80), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default="warning")
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=True)
    metric = db.Column(db.String(120), nullable=True)
    value = db.Column(db.Float, nullable=True)
    baseline = db.Column(db.Float, nullable=True)
    detected_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    resolved_at = db.Column(db.DateTime, nullable=True)


# ─────────────────────────────────────────────
# 9. ANOMALY DETECTION & REPEAT-EVENT RULES
#    (Phase 1 — pates standards / PC only)
# ─────────────────────────────────────────────
class AnomalyScore(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_anomaly_scores"

    id       = db.Column(db.Integer, primary_key=True)
    ligne_id = db.Column(db.Integer, db.ForeignKey("lignes.id"), nullable=False, index=True)
    date     = db.Column(db.Date, nullable=False, index=True)

    # Raw feature values used for this score (denormalized for easy SQL queries
    # without joining back to trs_records).
    trs_jour               = db.Column(db.Float, nullable=True)
    temps_arret             = db.Column(db.Float, nullable=True)
    arrets_curative_jour    = db.Column(db.Float, nullable=True)
    arrets_preventif_jour   = db.Column(db.Float, nullable=True)

    # Ligne's own historical mean for trs_jour, stamped per run — lets the
    # "TRS chute anormale" panel compute ecart_pct without a window function.
    trs_jour_baseline_mean = db.Column(db.Float, nullable=True)

    score      = db.Column(db.Float, nullable=False)  # raw IsolationForest decision_function
    is_anomaly = db.Column(db.Boolean, nullable=False, default=False)  # predict() == -1
    severity   = db.Column(db.String(20), nullable=False, default="normal")  # normal/warning/critical
    reason     = db.Column(db.String(255), nullable=True)  # e.g. "TRS chute anormale, temps d'arret anormal"
    departement = db.Column(db.String(30), nullable=False, default="pates_standards")

    model_run_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        db.UniqueConstraint("ligne_id", "date", name="uq_ai_anomaly_score_ligne_date"),
    )

    def __repr__(self) -> str:
        return f"<AnomalyScore ligne={self.ligne_id} date={self.date} score={self.score}>"


class RepeatArretAlert(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_repeat_arret_alerts"

    id               = db.Column(db.Integer, primary_key=True)
    ligne_id         = db.Column(db.Integer, db.ForeignKey("lignes.id"), nullable=False, index=True)
    cause            = db.Column(db.String(50), nullable=False, index=True)  # e.g. "arret_curatif"
    window_days      = db.Column(db.Integer, nullable=False)
    window_start     = db.Column(db.Date, nullable=False)
    window_end       = db.Column(db.Date, nullable=False, index=True)
    nb_fois          = db.Column(db.Integer, nullable=False)  # days with non-zero duration in window
    total_duration_h = db.Column(db.Float, nullable=True)
    severity         = db.Column(db.String(20), nullable=False, default="warning")
    departement      = db.Column(db.String(30), nullable=False, default="pates_standards")
    detected_at      = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        db.UniqueConstraint("ligne_id", "cause", "window_end", name="uq_ai_repeat_arret_ligne_cause_window"),
    )

    def __repr__(self) -> str:
        return f"<RepeatArretAlert ligne={self.ligne_id} cause={self.cause} nb_fois={self.nb_fois}>"


class RepeatReclamationAlert(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_repeat_reclamation_alerts"

    id             = db.Column(db.Integer, primary_key=True)
    article        = db.Column(db.String(255), nullable=False, index=True)
    defaut_qualite = db.Column(db.String(255), nullable=False, index=True)
    window_days    = db.Column(db.Integer, nullable=False)
    window_start   = db.Column(db.Date, nullable=False)
    window_end     = db.Column(db.Date, nullable=False, index=True)
    nb_fois        = db.Column(db.Integer, nullable=False)
    severity       = db.Column(db.String(20), nullable=False, default="warning")
    departement    = db.Column(db.String(30), nullable=True, default="pates_standards")
    detected_at    = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        db.UniqueConstraint("article", "defaut_qualite", "window_end", name="uq_ai_repeat_recl_article_defaut_window"),
    )

    def __repr__(self) -> str:
        return f"<RepeatReclamationAlert article={self.article} defaut={self.defaut_qualite} nb_fois={self.nb_fois}>"


class DataQualityNote(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_data_quality_notes"

    id         = db.Column(db.Integer, primary_key=True)
    source     = db.Column(db.String(80), nullable=False, index=True)  # "anomaly_detection" / "repeat_reclamation" / ...
    note_type  = db.Column(db.String(80), nullable=False)              # "unknown_ligne_code", "mojibake_value", ...
    detail     = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __init__(
        self,
        source: str,
        note_type: str,
        detail: Optional[str] = None,
    ) -> None:
        self.source = source
        self.note_type = note_type
        self.detail = detail

    def __repr__(self) -> str:
        return f"<DataQualityNote source={self.source} type={self.note_type}>"


# ── TRS Prediction ────────────────────────────────────────────────────────────
# One row per (department, line, prediction_date).
# Stores tomorrow's predicted TRS + confidence interval + model quality metric.
# Upsert-safe: re-running the script updates the existing row (no duplicates).

class TrsPrediction(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_trs_predictions"

    id                  = db.Column(db.Integer, primary_key=True)

    # FK to lignes.id — works for all 3 departments (EMP/PS lines are seeded at boot)
    ligne_id            = db.Column(db.Integer, db.ForeignKey("lignes.id"), nullable=True, index=True)
    ligne_code          = db.Column(db.String(50),  nullable=False, index=True)   # "CC1" / "EPC1" / "Lasagne"
    departement         = db.Column(db.String(10),  nullable=False, index=True)   # "PC" / "EMP" / "PS"

    prediction_date     = db.Column(db.Date,        nullable=False, index=True)   # the day being predicted (J+1)
    predicted_trs_jour  = db.Column(db.Float,       nullable=False)               # predicted TRS  0.0 – 1.0
    ci_low              = db.Column(db.Float,        nullable=True)               # 10th percentile of the 200 trees
    ci_high             = db.Column(db.Float,        nullable=True)               # 90th percentile of the 200 trees

    # "random_forest" once enough history, "baseline_dow" while data is still accumulating
    model_type          = db.Column(db.String(20),  nullable=False)

    # MAE measured on the last-30-day holdout — None for baseline (no holdout available)
    mae_test            = db.Column(db.Float,        nullable=True)

    model_run_at        = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "departement", "ligne_code", "prediction_date",
            name="uq_ai_trs_prediction_dept_ligne_date",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<TrsPrediction {self.departement}/{self.ligne_code}"
            f" {self.prediction_date} pred={self.predicted_trs_jour:.3f}"
            f" [{self.model_type}]>"
        )


# ── AI retrain watchdog ───────────────────────────────────────────────────────
# One row per department. Stores the last-seen write-activity fingerprint
# (sum of pg_stat_user_tables insert/update/delete counters across that
# department's source tables) so the daily watchdog can skip retraining when
# nothing actually changed -- catches direct DB edits, not just app imports.

class AiRetrainWatermark(db.Model):  # type: ignore[name-defined]
    __tablename__ = "ai_retrain_watermark"

    departement = db.Column(db.String(30), primary_key=True)
    write_count = db.Column(db.BigInteger, nullable=False, default=0)
    checked_at  = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<AiRetrainWatermark {self.departement} write_count={self.write_count}>"

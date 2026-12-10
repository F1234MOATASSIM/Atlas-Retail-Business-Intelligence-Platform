# Rôle : créer une classe principale qui représente toutes les erreurs de notre projet Retail BI
class RetailBIError(Exception):
    """Base class for all project errors."""

# Rôle : représenter les erreurs qui se produisent pendant l'extraction des données
class ExtractionError(RetailBIError):
    """A source could not be extracted."""

# Rôle : signaler que le fichier demandé est introuvable
class SourceNotFoundError(ExtractionError):
    """The source file does not exist."""

# Rôle : signaler que le fichier existe, mais que son contenu n'est pas compatible avec ce que le programme attend
class IncompatibleSourceError(ExtractionError):
    """The source exists but its content is not what we expect."""

# Rôle : signaler un problème lors de la récupération des données depuis une source HTTP
class HttpExtractionError(ExtractionError):
    """The HTTP source failed (after retries if the error was transient)."""

# Rôle : signaler un problème dans la qualité des données
# exemple : Un prix est négatif / Une valeur obligatoire est vide / etc.
class ValidationError(RetailBIError):
    """A data quality rule failed (will be used in part C)."""


# pour validation 
class QualityGateError(ValidationError):
    """A critical quality check failed: warehouse publication is blocked."""
# Rôle : signaler une erreur dans le Data Warehouse
class WarehouseError(RetailBIError):
    """The warehouse could not be built, verified or opened."""
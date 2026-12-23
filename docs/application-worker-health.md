# Read-only application worker and data-volume health

The authenticated Control Center now can report this worker's cumulative user
and system CPU seconds, peak / current resident memory (when supported), active
Python threads, approximate current open descriptor count, and total/available
filesystem capacity for the configured data volume. These are point-in-time
numerical observations with unavailable values left null, not a periodic or
CloudWatch host monitor. The volume may be shared. No process IDs, environment
variables, file paths or descriptor names, network traffic, credentials, precise
locations or user data are returned or persisted. No additional service, system
configuration, cost, external alert, restart or production operation is required
besides the existing controlled Staging code release.

The earlier independent host snapshot / Telegram monitor is still a separate
operator setup with explicit destination and permissions; it is not declared
active by this worker panel. Tests cover unsupported OS, unavailable metrics,
actual read-only snapshot and scoped dashboard rendering.

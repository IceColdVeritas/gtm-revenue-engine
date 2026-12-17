-- One row per transition, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."stage_transitions"
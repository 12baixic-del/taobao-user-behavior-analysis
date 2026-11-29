-- 输入为五列无表头 CSV，按首次命中的质量问题归类。
CREATE OR REPLACE TEMP VIEW classified AS
WITH parsed AS (
    SELECT TRY_CAST(user_id AS BIGINT) user_id,
           TRY_CAST(item_id AS BIGINT) item_id,
           TRY_CAST(category_id AS BIGINT) category_id,
           TRIM(behavior) behavior,
           TRY_CAST(epoch AS BIGINT) epoch,
           COALESCE(TRIM(user_id), '') = '' OR COALESCE(TRIM(item_id), '') = ''
             OR COALESCE(TRIM(category_id), '') = '' OR COALESCE(TRIM(behavior), '') = ''
             OR COALESCE(TRIM(epoch), '') = '' AS missing,
           COALESCE(regexp_full_match(TRIM(user_id), '[+-]?[0-9]+'), false)
             AND COALESCE(regexp_full_match(TRIM(item_id), '[+-]?[0-9]+'), false)
             AND COALESCE(regexp_full_match(TRIM(category_id), '[+-]?[0-9]+'), false) AS integer_ids,
           COALESCE(regexp_full_match(TRIM(epoch), '[+-]?[0-9]+'), false) AS integer_epoch
    FROM source_events
)
SELECT user_id, item_id, category_id, behavior, epoch,
       CASE
           WHEN missing THEN 'missing'
           WHEN NOT integer_ids OR user_id IS NULL OR item_id IS NULL OR category_id IS NULL
             OR least(user_id, item_id, category_id) <= 0 THEN 'invalid_id'
           WHEN behavior NOT IN ('pv', 'fav', 'cart', 'buy') THEN 'invalid_behavior'
           WHEN NOT integer_epoch OR epoch IS NULL THEN 'invalid_timestamp'
           WHEN epoch < epoch(TIMESTAMP '2017-11-24 16:00:00')
             OR epoch >= epoch(TIMESTAMP '2017-12-03 16:00:00') THEN 'outside_window'
           ELSE 'valid'
       END AS quality
FROM parsed;

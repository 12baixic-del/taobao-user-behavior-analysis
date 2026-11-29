-- query: overview
SELECT count(*) events, count(DISTINCT user_id) users, count(DISTINCT item_id) items,
       count(DISTINCT category_id) categories, count_if(behavior = 'pv') pv,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'pv') pv_users,
       count_if(behavior = 'buy') buy_events,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'buy') buy_users,
       min(day) first_day, max(day) last_day
FROM events;

-- query: behaviors
SELECT behavior, count(*) events, count(DISTINCT user_id) users FROM events
GROUP BY behavior ORDER BY events DESC;

-- query: daily
SELECT day, count_if(behavior = 'pv') pv, count(DISTINCT user_id) dau,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'pv') pv_users,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'buy') buy_users,
       count_if(behavior = 'buy') buy_events, count_if(behavior = 'cart') cart,
       count_if(behavior = 'fav') fav
FROM events GROUP BY day ORDER BY day;

-- query: hourly
SELECT day, ((epoch + 28800) // 3600) % 24 AS hour_cst, count_if(behavior = 'pv') pv,
       count(DISTINCT user_id) active_users, count_if(behavior = 'buy') buy_events
FROM events GROUP BY day, hour_cst ORDER BY day, hour_cst;

-- query: categories
SELECT category_id, count_if(behavior = 'pv') pv,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'pv') pv_users,
       count(DISTINCT user_id) FILTER (WHERE behavior = 'buy') buy_users,
       count_if(behavior = 'cart') cart, count_if(behavior = 'fav') fav,
       count_if(behavior = 'buy') buy_events
FROM events GROUP BY category_id HAVING pv > 0 ORDER BY pv DESC, category_id LIMIT 12;

-- query: user_features
CREATE OR REPLACE TEMP TABLE user_features AS
SELECT user_id, min(day) first_day, max(day) last_day, count(DISTINCT day) active_days,
       count(*) events, count_if(behavior = 'buy') buys,
       min(epoch) FILTER (WHERE behavior = 'pv') first_pv,
       count_if(behavior = 'cart') cart, count_if(behavior = 'fav') fav
FROM events GROUP BY user_id;

-- query: coverage
SELECT count(*) FILTER (WHERE first_pv IS NOT NULL) browse,
       count(*) FILTER (WHERE first_pv IS NOT NULL AND cart > 0) cart,
       count(*) FILTER (WHERE first_pv IS NOT NULL AND fav > 0) fav,
       count(*) FILTER (WHERE first_pv IS NOT NULL AND cart + fav > 0) intent,
       count(*) FILTER (WHERE first_pv IS NOT NULL AND buys > 0) buy
FROM user_features;

-- query: purchase_frequency
SELECT buys, count(*) users FROM user_features GROUP BY buys ORDER BY buys;

-- query: activity
SELECT active_days, count(*) users, sum(events)::BIGINT events,
       count_if(buys > 0) buyers, count_if(buys >= 2) repeat_buyers
FROM user_features GROUP BY active_days ORDER BY active_days;

-- query: rf_segments
WITH labeled AS (
    SELECT *, date_diff('day', user_features.last_day, observation.last_day) recency
    FROM user_features CROSS JOIN (SELECT max(last_day) last_day FROM user_features) observation
), segments AS (
    SELECT *, CASE WHEN buys >= 2 AND recency <= 2 THEN 'recent_repeat'
                   WHEN buys >= 2 THEN 'earlier_repeat'
                   WHEN buys = 1 THEN 'single_buy'
                   WHEN recency <= 2 THEN 'recent_no_buy'
                   ELSE 'earlier_no_buy' END segment
    FROM labeled
)
SELECT segment, count(*) users, round(avg(active_days), 3) mean_active_days,
       round(avg(buys), 3) mean_buy_events FROM segments GROUP BY segment ORDER BY users DESC;

-- query: cohort
WITH active AS (SELECT DISTINCT user_id, day FROM events),
observed AS (
    SELECT first_day cohort_date, date_diff('day', first_day, day) day_offset,
           count(*) active_users
    FROM active JOIN user_features USING(user_id) GROUP BY cohort_date, day_offset
), sizes AS (
    SELECT first_day cohort_date, count(*) cohort_users FROM user_features GROUP BY first_day
), calendar AS (
    SELECT cohort_date, cohort_users, day_offset
    FROM sizes CROSS JOIN range(0, 9) AS offsets(day_offset)
    WHERE cohort_date + day_offset::INTEGER <= (SELECT max(last_day) FROM user_features)
)
SELECT cohort_date, day_offset, cohort_users, COALESCE(active_users, 0) active_users
FROM calendar LEFT JOIN observed USING(cohort_date, day_offset) ORDER BY cohort_date, day_offset;

-- query: user_paths
-- 采用整个观察期。每一步须严格晚于上一步，同秒不能证明先后。
WITH intent AS (
    SELECT e.user_id, min(e.epoch) intent_epoch
    FROM events e JOIN user_features u ON e.user_id = u.user_id AND e.epoch > u.first_pv
    WHERE e.behavior IN ('cart', 'fav') GROUP BY e.user_id
), converted AS (
    SELECT count(DISTINCT e.user_id) users
    FROM events e JOIN intent i ON e.user_id = i.user_id AND e.epoch > i.intent_epoch
    WHERE e.behavior = 'buy'
)
SELECT (SELECT count(first_pv) FROM user_features) browse,
       (SELECT count(*) FROM intent) intent, (SELECT users FROM converted) buy;

-- query: item_paths
-- 仅在有意向的配对中寻找前置浏览，其余浏览配对只计入漏斗分母。
WITH relevant AS (
    SELECT DISTINCT user_id, item_id FROM events WHERE behavior IN ('cart', 'fav')
), first_views AS (
    SELECT e.user_id, e.item_id, min(e.epoch) first_pv
    FROM events e SEMI JOIN relevant USING(user_id, item_id)
    WHERE e.behavior = 'pv' GROUP BY e.user_id, e.item_id
), intent AS (
    SELECT e.user_id, e.item_id, min(e.epoch) intent_epoch
    FROM events e JOIN first_views v
      ON e.user_id = v.user_id AND e.item_id = v.item_id AND e.epoch > v.first_pv
    WHERE e.behavior IN ('cart', 'fav') GROUP BY e.user_id, e.item_id
), converted AS (
    SELECT DISTINCT e.user_id, e.item_id
    FROM events e JOIN intent i
      ON e.user_id = i.user_id AND e.item_id = i.item_id AND e.epoch > i.intent_epoch
    WHERE e.behavior = 'buy'
)
SELECT (SELECT count(*) FROM (SELECT user_id, item_id FROM events WHERE behavior = 'pv' GROUP BY user_id, item_id)) browse,
       (SELECT count(*) FROM intent) intent, count(*) buy, count(DISTINCT user_id) buy_users
FROM converted;

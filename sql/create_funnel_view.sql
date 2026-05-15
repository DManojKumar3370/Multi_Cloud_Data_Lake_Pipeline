-- Create Funnel Analysis View for Clickstream Events
-- This view calculates user conversion funnels across the event pipeline:
-- page_view -> product_view -> add_to_cart -> purchase

CREATE OR REPLACE VIEW clickstream_gcs.funnel_analysis AS
WITH user_events AS (
    SELECT 
        user_id,
        event_date,
        event_type,
        COUNT(*) as event_count
    FROM clickstream_gcs.events
    WHERE event_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY user_id, event_date, event_type
),
funnel_stages AS (
    SELECT
        COUNT(DISTINCT CASE WHEN ue1.event_type = 'page_view' THEN ue1.user_id END) as total_page_views_users,
        COUNT(DISTINCT CASE WHEN ue2.event_type = 'product_view' THEN ue2.user_id END) as total_product_views_users,
        COUNT(DISTINCT CASE WHEN ue3.event_type = 'add_to_cart' THEN ue3.user_id END) as total_add_to_cart_users,
        COUNT(DISTINCT CASE WHEN ue4.event_type = 'purchase' THEN ue4.user_id END) as total_purchases_users,
        CAST(COUNT(DISTINCT CASE WHEN ue2.event_type = 'product_view' THEN ue2.user_id END) AS FLOAT) / 
            NULLIF(COUNT(DISTINCT CASE WHEN ue1.event_type = 'page_view' THEN ue1.user_id END), 0) * 100 
            as product_view_conversion_rate,
        CAST(COUNT(DISTINCT CASE WHEN ue3.event_type = 'add_to_cart' THEN ue3.user_id END) AS FLOAT) / 
            NULLIF(COUNT(DISTINCT CASE WHEN ue2.event_type = 'product_view' THEN ue2.user_id END), 0) * 100 
            as add_to_cart_conversion_rate,
        CAST(COUNT(DISTINCT CASE WHEN ue4.event_type = 'purchase' THEN ue4.user_id END) AS FLOAT) / 
            NULLIF(COUNT(DISTINCT CASE WHEN ue3.event_type = 'add_to_cart' THEN ue3.user_id END), 0) * 100 
            as purchase_conversion_rate,
        CAST(COUNT(DISTINCT CASE WHEN ue4.event_type = 'purchase' THEN ue4.user_id END) AS FLOAT) / 
            NULLIF(COUNT(DISTINCT CASE WHEN ue1.event_type = 'page_view' THEN ue1.user_id END), 0) * 100 
            as end_to_end_conversion_rate
    FROM user_events ue1
    LEFT JOIN user_events ue2 ON ue1.user_id = ue2.user_id AND ue2.event_type = 'product_view'
    LEFT JOIN user_events ue3 ON ue1.user_id = ue3.user_id AND ue3.event_type = 'add_to_cart'
    LEFT JOIN user_events ue4 ON ue1.user_id = ue4.user_id AND ue4.event_type = 'purchase'
    WHERE ue1.event_type = 'page_view'
)
SELECT 
    total_page_views_users,
    total_product_views_users,
    total_add_to_cart_users,
    total_purchases_users,
    ROUND(product_view_conversion_rate, 2) as product_view_conversion_pct,
    ROUND(add_to_cart_conversion_rate, 2) as add_to_cart_conversion_pct,
    ROUND(purchase_conversion_rate, 2) as purchase_conversion_pct,
    ROUND(end_to_end_conversion_rate, 2) as end_to_end_conversion_pct,
    CURRENT_TIMESTAMP as report_timestamp
FROM funnel_stages;

-- Alternative simpler version using conditional aggregation
CREATE OR REPLACE VIEW clickstream_gcs.funnel_analysis_simple AS
SELECT 
    COUNT(DISTINCT CASE WHEN event_type = 'page_view' THEN user_id END) as total_page_views_users,
    COUNT(DISTINCT CASE WHEN event_type = 'product_view' THEN user_id END) as total_product_views_users,
    COUNT(DISTINCT CASE WHEN event_type = 'add_to_cart' THEN user_id END) as total_add_to_cart_users,
    COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN user_id END) as total_purchases_users,
    COUNT(DISTINCT user_id) as total_unique_users,
    CAST(COUNT(DISTINCT CASE WHEN event_type IN ('purchase', 'add_to_cart', 'product_view') THEN user_id END) AS FLOAT) / 
        NULLIF(COUNT(DISTINCT CASE WHEN event_type = 'page_view' THEN user_id END), 0) * 100 
        as engagement_rate
FROM clickstream_gcs.events
WHERE event_date >= CURRENT_DATE - INTERVAL '30 days';

from django.urls import path

from . import api_v1, course_views, views


app_name = "practice"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("daily-challenge/", views.daily_challenge, name="daily-challenge"),
    path("courses/", course_views.course_list, name="courses"),
    path("courses/<slug:course_slug>/", course_views.course_detail, name="course-detail"),
    path("courses/<slug:course_slug>/<slug:lesson_slug>/", course_views.course_lesson, name="course-lesson"),
    path("test/", views.test_page, name="test"),
    path("tutor/", views.tutor_page, name="tutor"),
    path("privacy/", views.privacy_policy, name="privacy-policy"),
    path("terms/", views.terms_of_service, name="terms-of-service"),
    path("robots.txt", views.robots_txt, name="robots-txt"),
    path("ads.txt", views.ads_txt, name="ads-txt"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap-xml"),
    path(".well-known/api-catalog", views.api_catalog, name="api-catalog"),
    path(".well-known/oauth-protected-resource", views.oauth_protected_resource, name="oauth-protected-resource"),
    path(".well-known/oauth-authorization-server", views.oauth_authorization_server, name="oauth-authorization-server"),
    path(".well-known/openid-configuration", views.openid_configuration, name="openid-configuration"),
    path(".well-known/jwks.json", views.jwks_json, name="jwks-json"),
    path(".well-known/mcp/server-card.json", views.mcp_server_card, name="mcp-server-card"),
    path(".well-known/mcp/server-cards.json", views.mcp_server_card, name="mcp-server-cards"),
    path(".well-known/agent-skills/index.json", views.agent_skills_index, name="agent-skills-index"),
    path(".well-known/skills/index.json", views.agent_skills_index, name="skills-index"),
    path(".well-known/agent-skills/english-practice/SKILL.md", views.agent_skill_file, name="agent-skill-file"),
    path(".well-known/ai-catalog.json", views.ai_catalog, name="ai-catalog"),
    path(".well-known/agent-card.json", views.agent_card, name="agent-card"),
    path(".well-known/poppy.json", views.poppy_manifest, name="poppy-manifest"),
    path("auth.md", views.auth_md, name="auth-md"),
    path("llms.txt", views.llms_txt, name="llms-txt"),
    path("api/tests/start/", views.start_test, name="test-start"),
    path("api/tests/<str:test_id>/answer/", views.answer_test, name="test-answer"),
    path("api/tests/<str:test_id>/results/", views.test_results, name="test-results"),
    path("api/tests/<str:test_id>/retry/", views.retry_test, name="test-retry"),
    path("api/vocabulary/sample/", views.vocabulary_sample, name="vocabulary-sample"),
    path("api/vocabulary/lookup/", views.vocabulary_lookup, name="vocabulary-lookup"),
    # API v1
    path("api/v1/learner/profile/", api_v1.learner_profile_api, name="api-v1-learner-profile"),
    path("api/v1/learner/reviews/", api_v1.learner_reviews_api, name="api-v1-learner-reviews"),
    path("api/v1/learner/record-review/", api_v1.record_skill_review_api, name="api-v1-record-review"),
    path("api/v1/assessments/start/", api_v1.assessment_start_api, name="api-v1-assessment-start"),
    path("api/v1/assessments/diagnostic/", api_v1.diagnostic_assessment_api, name="api-v1-diagnostic"),
    path("api/v1/questions/contrastive/", api_v1.contrastive_explanation_api, name="api-v1-contrastive"),
    path("api/v1/speaking/evaluate/", api_v1.speaking_evaluate_api, name="api-v1-speaking-evaluate"),
    path("api/v1/vocabulary/cards/", api_v1.vocabulary_cards_api, name="api-v1-vocabulary-cards"),
    path("api/v1/vocabulary/submit-example/", api_v1.vocabulary_sentence_evaluate_api, name="api-v1-vocabulary-evaluate"),
    path("api/v1/tutor/chat/", api_v1.tutor_chat_api, name="api-v1-tutor-chat"),
    path("api/v1/learning-plan/", api_v1.learning_plan_api, name="api-v1-learning-plan"),
]

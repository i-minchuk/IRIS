# Настройка входа по SSO (SAML 2.0)

ДокПоток IRIS поддерживает единый вход через любой SAML 2.0 Identity Provider
(ADFS, Keycloak, Azure AD / Entra ID и др.). Механизм: библиотека `python3-saml`
(OneLogin) на бэкенде, кнопка «Войти через SSO» на странице входа.

## Как это работает

1. Пользователь нажимает «Войти через SSO» → браузер идёт на
   `GET /api/v1/auth/saml/login` → бэкенд отвечает редиректом на IdP.
2. Пользователь проходит аутентификацию на IdP.
3. IdP POST-ит ответ на `POST /api/v1/auth/saml/acs` (Assertion Consumer Service).
4. Бэкенд проверяет подпись ответа, ищет пользователя по email (NameID)
   и при отсутствии **создаёт нового** (со случайным паролем, без прав),
   затем редиректит на `FRONTEND_URL/login?token=<access_token>`.
5. Фронтенд сохраняет токен и открывает систему.

## Что нужно от администратора IdP

- **Entity ID** IdP → `SAML_IDP_ENTITY_ID`
- **URL страницы входа (SSO URL)** → `SAML_IDP_SSO_URL`
- **Публичный подписывающий сертификат IdP** → `SAML_IDP_CERT`
  (одной строкой Base64, без строк `-----BEGIN/END CERTIFICATE-----`)

## Настройка Service Provider (нашей стороны)

1. Сгенерируйте самоподписанный сертификат SP (или получите отделённый CA):

   ```bash
   openssl req -x509 -newkey rsa:2048 -keyout saml_sp.key -out saml_sp.crt \
     -days 3650 -nodes -subj "/CN=iris-sp"
   ```

2. Откройте `project-root/backend/.env` и заполните секцию SSO
   (шаблон — в `.env.example`):

   ```bash
   BASE_URL=http://localhost:8000        # публичный URL бэкенда, как его видит IdP
   SAML_SP_CERT=<содержимое saml_sp.crt одной строкой>
   SAML_SP_KEY=<содержимое saml_sp.key одной строкой>
   SAML_IDP_ENTITY_ID=...
   SAML_IDP_SSO_URL=...
   SAML_IDP_CERT=...
   ```

3. Перезапустите бэкенд. Кнопка «Войти через SSO» появится на странице входа
   автоматически (фронтенд читает флаг `features.sso` из `/api/v1/meta`).

## Регистрация приложения в IdP

### Keycloak
1. Realm → Clients → Create: Client ID = `http://localhost:8000/auth/saml/metadata`
   (или ваш `BASE_URL` + путь), Client Protocol = `saml`.
2. Valid Redirect URIs: `<BASE_URL>/auth/saml/acs`.
3. Откройте вкладку **Keys** → экспортируйте сертификат → это `SAML_IDP_CERT`.
4. Mappers: добавьте `email` в атрибуты (NameID по умолчанию — email).

### ADFS (Windows Server)
1. ADFS Management → Add Relying Party Trust → вручную укажите данные:
   - Identifier: `http://localhost:8000/auth/saml/metadata`
   - URL: `http://localhost:8000/api/v1/auth/saml/acs` (через веб-сервер/прокси)
2. Откройте свойства доверия → Signature → добавьте SP-сертификат (`saml_sp.crt`).
3. Issuance Transform Rules: выпуск `Name ID` = `E-Mail-Address`.
4. `SAML_IDP_CERT` — сертификат подписи токенов ADFS
   (`Get-AdfsCertificate -CertificateType Token-Signing`).

### Azure AD / Entra ID
1. Enterprise Applications → New → Create your own → SAML.
2. Identifier (Entity ID): `http://localhost:8000/auth/saml/metadata`;
   Reply URL: `<BASE_URL>/auth/saml/acs`.
3. Атрибуты: `user.mail` → NameID.
4. Скачайте **Certificate (Base64)** из раздела SAML Signing Certificate.

## Проверка

- Метаданные SP: `curl http://localhost:8000/api/v1/auth/saml/metadata`
- `curl http://localhost:8000/api/v1/meta` → `features.sso: true`
- Кнопка SSO видна на странице входа; нажатие ведёт на страницу IdP.

## Безопасность и эксплуатация

- Бэкенд работает в strict-режиме SAML: ответы без валидной подписи отклоняются.
- Вход по паролю остаётся работать — SSO его дополняет, а не заменяет.
- Автосозданные пользователи получают минимальные права; назначение роли —
  вручную администратором (Администрирование → Пользователи).
- Для production: `BASE_URL` и `FRONTEND_URL` — только HTTPS-адреса,
  секреты храните в `.env`, который в git не коммитится.

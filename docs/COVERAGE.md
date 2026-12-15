# Coverage: Milanuncios web features against the CLI

Every page and operation of the Milanuncios web app (www.milanuncios.com) and the command that does it, from the route list of the web bundles (`docs/inventory.tsv`) plus the Stream Chat calls of the Messaging page. Nothing on the site needs a browser except two steps: the Imperva bot-check cookie (`reese84`, copied from the owner Chrome profile's files) and a card payment.

Status words: **done** = the command exists. A read *proven* answered live on a test account or a public page; a write previews offline and runs with `--confirm`. **Writes are proven only where a row says so**: the only usable test account is test account B (account A is suspended by the site), it has one chat with account A and no ad; ad publishing, ads writes, wallet and payment writes are therefore previews with no live run. **added now** = new on 15 Dec 2026 (unreleased). **impossible** = reason given.

Counts: 268 site routes (161 executable reads, 107 writes or reads that only preview); 210 bundle routes excluded as not site features (vendors, staff back-office, pre-production hosts, tracking); 1 unmapped; 12 commands or routes added now; every route has a command (`milanuncios api --help` lists them), 268 commands in all.

## Pages and tasks

| Site page / task | Command | Status |
|---|---|---|
| Search with filters, pages, saved filters | `search`, `search-form`, `search-classifieds`, `searchapi-search-count`, `searchapi-dictionaries-*`, `searchapi-locations` | done; search proven live on test account B (14 and 15 Dec) |
| Ad page, seller profile, similar ads | `item`, `profile`, `related-ads`, `trust-profile`, `trust-signals`, `addetail-classifieds-tracking`, `products-transactions-classifieds-reservation-status` | done; tracking and the reservation status proven live on 15 Dec (added now) |
| Contact the seller (first message, WhatsApp, phone) | `contact`, `contact-classifieds-phone`, `addetail-classifieds-whatsapp-intent` | done; previews only (a first message reaches a stranger: never sent from a test account) |
| Favourites and lead on a favourite | `favorites`, `favorite`, `unfavorite`, `favorites-clear`, `favorite-lead` | done; favourite and unfavourite proven on test account B (14 Dec) |
| Saved searches and alerts (rename, pause, counters) | `saved-searches`, `search-save`, `search-delete`, `search-update`, `searches`, `search-counter`, `userprofiles-users-savedsearches-put` | done; the v2 update route was added now (preview only) |
| Messages: inbox, open a chat, reply, read, hide, show, delete my message | `inbox`, `chat`, `reply`, `mark-read`, `hide`, `show`, `delete-message` | done; inbox, chat and reply proven on test account B (14 and 15 Dec); hide, show, mark-read and delete-message preview-tested only |
| Messages: send a picture or PDF | `reply CHAT --attach FILE` | added now, proven on test account B (the account's moderation holds the message: `pending_moderation: true`) |
| Messages: block and unblock a person, blocked list | `block`, `unblock`, `blocked` | added now, proven on test account B |
| Messages: report a person | `contact-moderation-api-users-reports-post`, `contact-moderation-api-reporting-reasons` | done (preview only: reports land with Milanuncios staff, never run live) |
| My ads: list, one ad, statistics | `listings`, `listing show`, `listing stats`, `ads-count`, `ad-detail` | done; not run in this pass (test account B has no ad) |
| Publish a new ad, edit, photos, delete | `listing create`, `listing options`, `listing edit`, `listing photo-add|photo-delete|photos`, `listing delete` | done, writes unproven here (no ad on the test account; an ad reaches the public) |
| Pause, resume, reserve, unreserve, renew | `listing pause|resume|reserve|unreserve|renew` | done, unproven writes |
| Promote an ad (highlight, schedule) and my purchases | `highlight-prices`, `purchases`, `products-classifieds-schedule*`, `product-ads` | done; buying a product needs a card (preview only) |
| Express shipping: offers, orders, addresses, pickup points | `deliveries`, `shipping-*` | done; not run in this pass (no order on the test account), writes preview only |
| Wallet: balance, movements, bank accounts, cards, withdrawals, KYC | `me` (balance), `wallet-movements`, `wallet-bank-accounts`, `wallets-users-payment-methods*`, `wallets-withdraws-post`, `wallets-users-kyc-*` | done; adding a card or a bank account and the KYC photo steps are browser steps (provider iframes): preview only |
| Profile: name, photo, location, seller type | `profile-name`, `profile-image`, `profile-location`, `seller-type` | done, unproven writes |
| Account: e-mail check, password reset, phone verification, 2-step, consents, data export, delete account | `email-verify*`, `password-reset`, `classifieds-users-verifyphone-post`, `userverifications-*`, `privacy-users-consents*`, `privacy-users-requests-export*`, `account-delete` | done, unproven writes |
| Cars: appraisal and instant offer (Vende tu coche) | `c2b-*`, `car-*` | done; appraisal requests reach dealers (preview only) |
| Shops (tiendas) | `stores-stores`, `stores-stores-get`, `stores-stores-ads` | done; not run in this pass |
| Log in and out | `logout`, automatic login from the stored jar or `MILANUNCIOS_*` credentials | done; the first bot-check cookie is copied from the owner Chrome profile's files |
| Realtime chat events (typing, presence) |  | impossible, no use for a CLI |
| Chat: several conversations selected at once | `hide` once per chat | done (the site's bulk button repeats the single call) |

## Routes by area

### Search and browse (43)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | personalisation | `v1/personalisations/{}/recently-related-favorite-ads` | `recent-favorite-ads` | read |
| GET | personalisation | `v1/recommended-ads` | `personalisation-recommended-ads` | read |
| GET | personalisation | `v1/related-items/professional-sort/{}` | `personalisation-related-items-professional-sort` | read |
| GET | personalisation | `v1/related-items/{}` | `personalisation-related-items` | read |
| GET | personalisation | `v1/user-recommendations/{}` | `recommendations` | read |
| GET | personalisation | `v2/related-classifieds/{}` | `personalisation-related-classifieds` | read |
| GET | personalisation | `v2/related-items/professional-sort/{}` | `personalisation-related-items-professional-sort-get` | read |
| GET | personalisation | `v2/related-items/{}` | `personalisation-related-items-get` | read |
| GET | personalisation | `v2/user-recommendations/{}` | `personalisation-user-recommendations` | read |
| GET | searchapi | `v1/ad-schemas` | `searchapi-ad-schemas` | read |
| GET | searchapi | `v1/breadcrumbs` | `breadcrumbs` | read |
| GET | searchapi | `v1/categories/{}` | `searchapi-categories` | read |
| GET | searchapi | `v1/categories/{}/category-hierarchy` | `category-hierarchy` | read |
| GET | searchapi | `v1/categories/{}/category-tree` | `searchapi-categories-category-tree` | read |
| GET | searchapi | `v1/crosslinks` | `searchapi-crosslinks` | read |
| GET | searchapi | `v1/dictionaries/cars/makes` | `searchapi-dictionaries-cars-makes` | read (new) |
| GET | searchapi | `v1/dictionaries/cars/models` | `searchapi-dictionaries-cars-models` | read |
| GET | searchapi | `v1/dictionaries/categories` | `searchapi-dictionaries-categories` | read |
| GET | searchapi | `v1/dictionaries/locations` | `searchapi-dictionaries-locations` | read |
| GET | searchapi | `v1/dictionaries/locations/regions` | `searchapi-dictionaries-locations-regions` | read |
| GET | searchapi | `v1/dictionaries/locations/regions/55` | `searchapi-dictionaries-locations-regions-55` | read |
| GET | searchapi | `v1/dictionaries/suggestions` | `searchapi-dictionaries-suggestions` | read |
| GET | searchapi | `v1/listing` | `search` | read |
| GET | searchapi | `v1/listing/saved-searches` | `searchapi-listing-saved-searches` | read |
| GET | searchapi | `v1/locations` | `searchapi-locations` | read |
| GET | searchapi | `v1/popular-searches/detail` | `searchapi-popular-searches-detail` | read |
| GET | searchapi | `v1/quickForm/search` | `searchapi-quickform-search` | read |
| GET | searchapi | `v1/search-listing/named-searches/near_me` | `searchapi-search-listing-named-searches-near-me` | read |
| GET | searchapi | `v1/stores/url` | `searchapi-stores-url` | read |
| GET | searchapi | `v1/vehicles/aggregations` | `searchapi-vehicles-aggregations` | read |
| GET | searchapi | `v2/form/search` | `search-form` | read |
| GET | searchapi | `v2/search-urls` | `searchapi-search-urls` | read |
| GET | searchapi | `v2/search-urls/anuncios/{}` | `searchapi-search-urls-anuncios` | read (new) |
| GET | searchapi | `v2/search-urls/barbacoas/{}` | `searchapi-search-urls-barbacoas` | read (new) |
| GET | searchapi | `v2/search-urls/vigilantes-y-porteros/{}` | `searchapi-search-urls-vigilantes-y-porteros` | read (new) |
| GET | searchapi | `v2/search-urls/{}` | `searchapi-search-urls-get` | read |
| GET | searchapi | `v2/search-urls/{}/{}` | `searchapi-search-urls-get3` | read (new) |
| GET | searchapi | `v2/search/{}/certificate` | `searchapi-search-certificate` | read |
| GET | searchapi | `v3/pole-position-ads` | `searchapi-pole-position-ads` | read |
| GET | searchapi | `v3/search/aggregations` | `searchapi-search-aggregations` | read |
| GET | searchapi | `v3/search/aggregations/category` | `searchapi-search-aggregations-category` | read |
| GET | searchapi | `v3/search/count` | `searchapi-search-count` | read |
| GET | searchapi | `v4/search-listing/carousel` | `searchapi-search-listing-carousel` | read |

### Ad page and seller (23)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | addetail | `v1/classifieds/{}/tracking` | `addetail-classifieds-tracking` | read (new) |
| GET | addetail | `v1/classifieds/{}/whatsapp-intent` | `addetail-classifieds-whatsapp-intent` | read |
| GET | addetail | `v3/classifieds/{}` | `addetail-classifieds` | read |
| GET | addetail | `v4/classifieds/{}` | `addetail-classifieds-get` | read |
| DELETE | classifieds | `api/v1/classifieds/{}` | `listing delete` | preview |
| GET | classifieds | `api/v1/classifieds/{}` | `classifieds-classifieds` | read |
| PUT | classifieds | `api/v1/classifieds/{}` | `classifieds-classifieds-put` | preview |
| GET | classifieds | `api/v1/users/{}/phoneVerificationStatus` | `classifieds-users-phoneverificationstatus` | read |
| GET | classifieds | `api/v2/classifieds/{}` | `ad-detail` | read |
| PUT | classifieds | `api/v2/classifieds/{}` | `ad-edit`, `listing edit` | preview |
| GET | monolith | `api/v2/related-ads/{}` | `related-ads` | read |
| GET | monolith | `api/v2/vip/anuncio.php` | `vip-ad` | read |
| GET | monolith | `api/v3/classifieds/{}/tagging` | `classifieds-tagging` | read |
| GET | monolith | `api/v3/items/{}/summarized-stats` | `items-summarized-stats` | read |
| GET | stores | `v2/stores` | `stores-stores` | read |
| GET | stores | `v2/stores/{}` | `stores-stores-get` | read |
| GET | stores | `v3/stores/{}/ads` | `stores-stores-ads` | read |
| GET | trust | `api/v1/users/{}/trust-signals` | `trust-signals` | read |
| PUT | userprofiles | `api/v1/users/{}/email-verifications` | `email-verify` | preview |
| GET | userprofiles | `v1/users/{}/co2-saving` | `userprofiles-users-co2-saving` | read |
| GET | userprofiles | `v1/users/{}/profiles/public` | `profile` | read |
| POST | userprofiles | `v2/users/{}/phone-verifications` | `userprofiles-users-phone-verifications-post` | preview |
| PUT | userprofiles | `v2/users/{}/phone-verifications` | `userprofiles-users-phone-verifications-put` | preview |

### Favourites and saved searches (22)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| POST | monolith | `api/v2/favoritos/bulkFavorites.php` | `bulk-favorites` | preview |
| POST | monolith | `api/v2/favoritos/deleteAllFavorites.php` | `favoritos-deleteallfavorites-post` | preview |
| POST | monolith | `api/v2/favoritos/deleteFavorite.php` | `favoritos-deletefavorite-post` | preview |
| POST | monolith | `api/v2/favoritos/favoritos.php` | `favoritos-favoritos-post` | preview |
| POST | monolith | `api/v2/favoritos/insertFavorite.php` | `favoritos-insertfavorite-post` | preview |
| GET | personalisation | `v1/personalisations/{}/favorites-no-contacted` | `personalisation-personalisations-favorites-no-contacted` | read |
| GET | personalisation | `v1/personalisations/{}/favorites-state-changed` | `favorites-state-changed` | read |
| GET | personalisation | `v1/personalisations/{}/price-drops` | `personalisation-personalisations-price-drops` | read |
| GET | personalisation | `v1/personalisations/{}/recently-viewed-ads` | `personal` | read |
| DELETE | personalisation | `v1/users/{}/favorites` | `favorites-clear` | preview |
| GET | personalisation | `v1/users/{}/favorites` | `favorites`, `favorites-clear` | read |
| POST | personalisation | `v1/users/{}/favorites` | `favorite` | preview |
| DELETE | personalisation | `v1/users/{}/favorites/{}` | `unfavorite` | preview |
| GET | searchapi | `users/{}/matchcounters` | `searches` | read |
| GET | searchapi | `users/{}/matchcounters/{}` | `search-counter` | read |
| POST | searchapi | `users/{}/matchcounters/{}` | `search-counter-mark` | preview |
| DELETE | userprofiles | `api/users/{}/savedsearches/{}` | `search-delete` | preview |
| GET | userprofiles | `api/v1/users/{}/savedsearches` | `saved-searches` | read |
| GET | userprofiles | `api/v1/users/{}/savedsearches/{}` | `search-update` | read |
| PUT | userprofiles | `api/v1/users/{}/savedsearches/{}` | `search-update` | preview |
| POST | userprofiles | `api/v2/users/{}/savedsearches` | `search-save` | preview |
| PUT | userprofiles | `api/v2/users/{}/savedsearches/{}` | `userprofiles-users-savedsearches-put` | preview (new) |

### Chat and contact (12)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | contact | `moderation-api/v1/reporting-reasons` | `contact-moderation-api-reporting-reasons` | read |
| POST | contact | `moderation-api/v1/users/{}/reports` | `contact-moderation-api-users-reports-post` | preview |
| POST | contact | `v1/chat/contact` | `contact` | preview |
| POST | contact | `v1/chat/session-token` | `block`, `blocked`, `chat`, `chats`, `delete-message`, `hide`, `mark-read`, `reply`, `show`, `unblock` | preview |
| POST | contact | `v1/contact` | `contact-contact-post` | preview |
| POST | contact | `v1/favourite-leads` | `favorite-lead` | preview |
| POST | contact | `v1/leads` | `contact-leads-post` | preview |
| GET | contact | `v2/predefined-phrases` | `contact-predefined-phrases` | read |
| GET | monolith | `api/freespee/contact.php` | `freespee-contact` | read |
| POST | monolith | `api/v1/mensajes/compartirAnuncio.php` | `mensajes-compartiranuncio-post` | preview |
| POST | monolith | `api/v2/mensajes/contactarAnunciante.php` | `mensajes-contactaranunciante-post` | preview |
| GET | monolith | `api/v2/messaging/get_item_list` | `messaging-get-item-list` | read |

### My ads: publish, edit, state, photos, stats (45)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| POST | classifieds | `api/v1/classified-quality-improver/car-classifier` | `car-classifier` | preview |
| POST | classifieds | `api/v1/classifieds` | `classifieds-classifieds-post` | preview |
| GET | classifieds | `api/v1/classifieds/{}/car-versions` | `car-versions` | read |
| GET | classifieds | `api/v1/classifieds/{}/identifiers` | `ad-identifiers` | read |
| GET | classifieds | `api/v1/classifieds/{}/media` | `listing photo-add`, `listing photo-delete`, `listing photos` | read |
| PUT | classifieds | `api/v1/classifieds/{}/media` | `listing photo-add`, `listing photo-delete` | preview |
| PUT | classifieds | `api/v1/classifieds/{}/status/ACTIVE` | `activate`, `listing resume` | preview |
| PUT | classifieds | `api/v1/classifieds/{}/status/PAUSED` | `listing pause`, `pause` | preview |
| POST | classifieds | `api/v1/classifieds/{}/status/release` | `listing unreserve` | preview |
| POST | classifieds | `api/v1/classifieds/{}/status/reserve` | `listing reserve` | preview |
| GET | classifieds | `api/v1/users/{}/classifieds/blockedCategories` | `blocked-categories` | read |
| POST | classifieds | `api/v2/classified-media/draft` | `classifieds-classified-media-draft-post` | preview |
| POST | classifieds | `api/v2/classifieds` | `ad-create`, `listing create` | preview |
| POST | classifieds | `api/v2/classifieds/draft` | `ad-create`, `listing create` | preview |
| GET | classifieds | `fieldRules/v1/bodyTypeAndDoors` | `classifieds-fieldrules-bodytypeanddoors` | read |
| GET | classifieds | `fieldRules/v1/carModel` | `classifieds-fieldrules-carmodel` | read |
| GET | classifieds | `fieldRules/v1/fuel` | `classifieds-fieldrules-fuel` | read |
| GET | classifieds | `fieldRules/v1/versionId` | `classifieds-fieldrules-versionid` | read |
| GET | classifieds | `fieldRules/v1/year` | `classifieds-fieldrules-year` | read |
| GET | classifieds | `fieldrules/v1/carModel` | `car-model-rules` | read |
| POST | classifieds | `v1/ad-prefill-suggestions` | `ad-prefill` | preview |
| GET | classifieds | `v1/car-recommended-price` | `car-recommended-price` | read |
| GET | classifieds | `v1/category-trees/pta` | `classifieds-category-trees-pta` | read |
| GET | classifieds | `v1/classifieds/{}/activation-requirements` | `activation-requirements` | read |
| GET | classifieds | `v1/classifieds/{}/publication-requirements` | `publication-requirements` | read |
| GET | classifieds | `v1/pta-form/{}` | `pta-form` | read |
| GET | classifieds | `v1/users/{}/classifieds` | `classifieds-users-classifieds` | read |
| GET | classifieds | `v1/users/{}/classifieds/count` | `ads-count`, `me` | read |
| GET | classifieds | `v2/form/pta/{}` | `pta-form-v2` | read |
| GET | classifieds | `v2/pta-form/{}` | `classifieds-pta-form` | read |
| GET | classifieds | `v2/users/{}/classifieds/{}/stats` | `classifieds-users-classifieds-stats`, `listing stats` | read |
| POST | classifieds | `v3/ad-media/draft` | `ad-create`, `listing create`, `listing photo-add` | preview |
| GET | classifieds | `v3/users/{}/classifieds` | `activate`, `ad-edit`, `ads`, `listing delete`, `listing edit`, `listing pause`, `listing photo-add`, `listing photo-delete`, `listing photos`, `listing renew`, `listing reserve`, `listing resume`, `listing show`, `listing stats`, `listing unreserve`, `listings`, `pause` | read |
| GET | products | `cars-c2b/v1/classifieds/{}` | `c2b-classified` | read |
| POST | products | `cars-c2b/v1/classifieds/{}/instant-offer/appraisal` | `c2b-appraisal-request` | preview |
| GET | products | `cars-c2b/v1/classifieds/{}/instant-offer/appraisal-simulation` | `c2b-appraisal-simulation` | read |
| POST | products | `cars-c2b/v1/pending-classifieds/{}/instant-offer/appraisal` | `c2b-pending-appraisal-request` | preview |
| GET | products | `cars-c2b/v1/pending-classifieds/{}/instant-offer/appraisal-simulation` | `c2b-pending-appraisal-simulation` | read |
| GET | products | `transactions/v1/classifieds/{}/reservation-status` | `products-transactions-classifieds-reservation-status` | read (new) |
| GET | products | `transactions/v1/me/classifieds/{}/reservation-status` | `products-transactions-me-classifieds-reservation-status` | read (new) |
| GET | products | `v1/classifieds/prices` | `highlight-prices` | read |
| DELETE | products | `v1/classifieds/{}/schedule` | `products-classifieds-schedule-delete` | preview |
| GET | products | `v1/classifieds/{}/schedule` | `products-classifieds-schedule` | read |
| POST | products | `v1/classifieds/{}/schedule` | `products-classifieds-schedule-post` | preview |
| POST | products | `v3/classifieds/{}/renew` | `listing renew`, `products-classifieds-renew-post` | preview |

### Promote and paid products (12)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | products | `cars-c2b/v1/form/standalone-personal-data` | `c2b-personal-data-form` | read |
| GET | products | `cars-c2b/v1/instant-offers/{}` | `c2b-instant-offer` | read |
| PATCH | products | `cars-c2b/v1/instant-offers/{}` | `c2b-offer-update` | preview |
| POST | products | `cars-c2b/v1/standalone-appraisal` | `c2b-appraisal` | preview |
| GET | products | `cars-c2b/v1/standalone-appraisal/{}` | `c2b-standalone-appraisal` | read |
| POST | products | `cars-c2b/v1/standalone-appraisal/{}/contact-info` | `c2b-contact-info` | preview |
| GET | products | `cars-c2b/v2/form/standalone/{}` | `c2b-standalone-form` | read |
| POST | products | `cars-c2b/v2/instant-offers/{}/appointment` | `products-cars-c2b-instant-offers-appointment-post` | preview |
| GET | products | `cars-c2b/v2/instant-offers/{}/dealers` | `products-cars-c2b-instant-offers-dealers` | read |
| GET | products | `cars-c2b/v2/instant-offers/{}/dealers/next-appointment` | `products-cars-c2b-instant-offers-dealers-next-appointment` | read |
| GET | products | `v1/accounts/{}/transactions/latest` | `transactions-latest` | read |
| GET | products | `v1/ads` | `product-ads` | read |

### Express shipping and offers (23)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | shipping | `api/v1/ads/{}/buyers/{}` | `shipping-ads-buyers` | read |
| PUT | shipping | `api/v1/buyer-offers/{}/status/accepted` | `shipping-buyer-offers-status-accepted-put` | preview |
| GET | shipping | `api/v1/classifieds/{}` | `shipping-classifieds` | read |
| GET | shipping | `api/v1/classifieds/{}/order-preview` | `shipping-classifieds-order-preview` | read |
| GET | shipping | `api/v1/classifieds/{}/shipment-methods` | `shipping-classifieds-shipment-methods` | read |
| PUT | shipping | `api/v1/offers/{}/order-status/cancelled` | `shipping-offers-order-status-cancelled-put` | preview |
| PUT | shipping | `api/v1/offers/{}/order-status/completed` | `shipping-offers-order-status-completed-put` | preview |
| PUT | shipping | `api/v1/offers/{}/status/rejected` | `shipping-offers-status-rejected-put` | preview |
| GET | shipping | `api/v1/pickup-points` | `shipping-pickup-points` | read |
| PUT | shipping | `api/v1/seller-offers/{}/order-status/{}` | `shipping-seller-offers-order-status-put` | preview |
| PUT | shipping | `api/v1/seller-offers/{}/status/{}` | `shipping-seller-offers-status-put` | preview |
| PUT | shipping | `api/v1/shipments/{}/status/{}` | `shipping-shipments-status-put` | preview |
| GET | shipping | `api/v1/users/{}/addresses` | `shipping-users-addresses` | read |
| POST | shipping | `api/v1/users/{}/addresses` | `shipping-users-addresses-post` | preview |
| DELETE | shipping | `api/v1/users/{}/addresses/{}` | `shipping-users-addresses-delete` | preview |
| PUT | shipping | `api/v1/users/{}/addresses/{}` | `shipping-users-addresses-put` | preview |
| GET | shipping | `api/v1/users/{}/detailed-offers` | `shipping-buyer-offers`, `shipping-seller-offers` | read |
| GET | shipping | `api/v1/users/{}/transaction-summary` | `shipping-transaction-summary` | read |
| GET | shipping | `api/v3/offers/{}` | `shipping-offers` | read |
| POST | shipping | `api/v4/buyers/{}/offers` | `shipping-buyers-offers-post` | preview |
| PUT | shipping | `api/v5/buyer-offers/{}/status/accepted` | `shipping-buyer-offers-status-accepted-put2` | preview |
| GET | shipping | `v1/classifieds` | `shipping-classifieds-get` | read |
| POST | shipping | `v1/outer/orders` | `shipping-outer-orders-post` | preview |

### Wallet, cards, bank, payments (36)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| GET | payments | `v1/fiscal-data/{}/status` | `payments-fiscal-data-status` | read |
| POST | payments | `v1/payments` | `payments-payments-post` | preview |
| POST | payments | `v1/payments/ppa` | `payments-payments-ppa-post` | preview |
| PUT | payments | `v1/payments/{}` | `payments-payments-put` | preview |
| PUT | payments | `v1/payments/{}/details` | `payments-payments-details-put` | preview |
| GET | payments | `v1/users/{}/purchases` | `purchases` | read |
| DELETE | payments | `v2/users/{}/billing` | `payments-users-billing-delete` | preview |
| GET | payments | `v2/users/{}/billing` | `payments-users-billing` | read |
| PUT | payments | `v2/users/{}/billing` | `payments-users-billing-put` | preview |
| GET | wallets | `api/v1/payins/{}` | `wallets-payins` | read |
| GET | wallets | `api/v1/payment-methods/cards/{}/status` | `wallets-payment-methods-cards-status` | read |
| GET | wallets | `api/v1/preauthorizations/{}` | `wallets-preauthorizations` | read |
| PUT | wallets | `api/v1/transactions/{}/direct-payments/{}` | `wallets-transactions-direct-payments-put` | preview |
| GET | wallets | `api/v1/transactions/{}/payin` | `wallets-transactions-payin` | read |
| PUT | wallets | `api/v1/transactions/{}/preauthorize` | `wallets-transactions-preauthorize-put` | preview |
| GET | wallets | `api/v1/users/{}` | `wallet-user` | read |
| PUT | wallets | `api/v1/users/{}` | `wallets-users-put` | preview |
| GET | wallets | `api/v1/users/{}/bank-accounts` | `wallet-bank-accounts` | read |
| POST | wallets | `api/v1/users/{}/bank-accounts` | `wallets-users-bank-accounts-post` | preview |
| DELETE | wallets | `api/v1/users/{}/bank-accounts/{}` | `wallets-users-bank-accounts-delete` | preview |
| PUT | wallets | `api/v1/users/{}/bank-accounts/{}` | `wallets-users-bank-accounts-put` | preview |
| POST | wallets | `api/v1/users/{}/kyc-documents` | `wallets-users-kyc-documents-post` | preview |
| POST | wallets | `api/v1/users/{}/kyc-documents/current/pages` | `wallets-users-kyc-documents-current-pages-post` | preview |
| POST | wallets | `api/v1/users/{}/kyc-documents/current/request-validation` | `wallets-users-kyc-documents-current-request-validation-post` | preview |
| POST | wallets | `api/v1/users/{}/kyc/session` | `wallets-users-kyc-session-post` | preview |
| GET | wallets | `api/v1/users/{}/payment-methods` | `wallets-users-payment-methods` | read |
| POST | wallets | `api/v1/users/{}/payment-methods/cards` | `wallets-users-payment-methods-cards-post` | preview |
| DELETE | wallets | `api/v1/users/{}/payment-methods/cards/{}` | `wallets-users-payment-methods-cards-delete` | preview |
| GET | wallets | `api/v1/users/{}/payment-methods/cards/{}` | `wallets-users-payment-methods-cards` | read |
| PUT | wallets | `api/v1/users/{}/payment-methods/cards/{}/default` | `wallets-users-payment-methods-cards-default-put` | preview |
| PUT | wallets | `api/v1/users/{}/payment-methods/{}/default` | `wallets-users-payment-methods-default-put` | preview |
| GET | wallets | `api/v1/users/{}/validations/sca` | `wallet-sca-validation` | read |
| POST | wallets | `api/v1/users/{}/validations/sca` | `wallets-users-validations-sca-post` | preview |
| POST | wallets | `api/v1/users/{}/validations/sca-consents` | `wallets-users-validations-sca-consents-post` | preview |
| GET | wallets | `api/v1/users/{}/wallets/main/movements` | `wallet-movements` | read |
| POST | wallets | `api/v1/withdraws` | `wallets-withdraws-post` | preview |

### Account, privacy, verification, consent (26)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| POST | authentication | `v1/auth/reset-password` | `authentication-auth-reset-password-post` | preview |
| POST | authentication | `v1/users/remember-password-requests` | `password-reset` | preview |
| POST | authentication | `v2/auth/logout` | `logout` | preview |
| POST | monolith | `api/v2/publicar/compruebaVerificado.php` | `publicar-compruebaverificado-post` | preview |
| POST | monolith | `api/v2/snb/listado.php` | `snb-listado-post` | preview |
| POST | monolith | `api/v3/logins` | `logins-post` | preview |
| POST | monolith | `api/v3/logout` | `logout-post` | preview |
| GET | monolith | `api/v3/sessions/current` | `sessions-current` | read |
| GET | monolith | `denunciar/marca-enviada.php` | `denunciar-marca-enviada` | read |
| POST | monolith | `users/delete-account` | `account-delete` | preview |
| GET | privacy | `api/v1/users/{}/consents` | `privacy-users-consents` | read |
| POST | privacy | `api/v1/users/{}/consents` | `privacy-users-consents-post` | preview |
| POST | privacy | `v1/users/{}/requests/delete` | `privacy-users-requests-delete-post` | preview |
| GET | privacy | `v1/users/{}/requests/export` | `privacy-users-requests-export` | read |
| POST | privacy | `v1/users/{}/requests/export` | `privacy-users-requests-export-post` | preview |
| GET | privacy | `v1/users/{}/requests/export/files/current` | `privacy-users-requests-export-files-current` | read |
| GET | privacy | `v1/users/{}/requests/{}/export/download` | `privacy-users-requests-export-download` | read |
| POST | userprofiles | `api/v1/users/{}/email-verification-requests` | `email-verify-request` | preview |
| PUT | userprofiles | `api/v1/users/{}/location` | `profile-location` | preview |
| PUT | userprofiles | `api/v1/users/{}/name` | `profile-name` | preview |
| PUT | userprofiles | `api/v1/users/{}/seller-type` | `seller-type` | preview |
| GET | userprofiles | `v1/users-verifications/{}` | `userprofiles-users-verifications` | read |
| POST | userprofiles | `v1/users/{}/images` | `profile-image` | preview |
| GET | userprofiles | `v1/users/{}/profiles/private` | `me` | read |
| GET | userprofiles | `v1/users/{}/pta-verifications/category/{}` | `pta-verifications` | read |
| POST | userverifications | `api/v1/users/{}/verifications/2fa` | `userverifications-users-verifications-2fa-post` | preview |

### Other routes (cars, misc) (26)

| Method | Service | Route | Command | Mode |
|---|---|---|---|---|
| POST | aisearchapi | `v3/search/ai` | `aisearchapi-search-ai-post` | preview |
| GET | classifieds | `api/v1/classified-quality-improver/recommended-price` | `recommended-price` | read |
| GET | classifieds | `api/v1/users/{}/locations/current` | `classifieds-users-locations-current` | read |
| POST | classifieds | `api/v1/users/{}/verifyPhone` | `classifieds-users-verifyphone-post` | preview |
| GET | classifieds | `v1/category-trees/search` | `classifieds-category-trees-search` | read |
| GET | classifieds | `v1/cross-publishing-suggestions/{}` | `cross-publishing` | read |
| GET | classifieds | `v1/dictionaries/cars/models` | `classifieds-dictionaries-cars-models` | read |
| GET | classifieds | `v1/locality/{}/localities` | `classifieds-locality-localities` | read |
| GET | classifieds | `v1/locations/autocomplete` | `classifieds-locations-autocomplete` | read |
| GET | classifieds | `v1/locations/autocomplete/{}` | `classifieds-locations-autocomplete-get` | read |
| GET | classifieds | `v1/locations/geocode` | `classifieds-locations-geocode` | read |
| GET | classifieds | `v1/locations/reverseGeocode` | `classifieds-locations-reversegeocode` | read |
| GET | contact | `v1/classifieds/{}/phone` | `contact-classifieds-phone` | read |
| GET | contact | `v1/sessions/current/users/{}` | `session-user` | read |
| GET | contact | `v1/stores/{}/phone` | `contact-stores-phone` | read |
| DELETE | moderation | `api/v1/tasks/{}` | `moderation-tasks-delete` | preview |
| GET | products | `v2/accounts/{}/balance` | `me` | read |
| GET | searchapi | `fieldRules/v1/carModel` | `searchapi-fieldrules-carmodel` | read |
| POST | searchapi | `v1/dealers` | `searchapi-dealers-post` | preview |
| GET | searchapi | `v1/seo-tags/{}` | `seo-tags` | read |
| GET | searchapi | `v3/bumpedad` | `searchapi-bumpedad` | read |
| GET | searchapi | `v3/classifieds` | `search-classifieds` | read |
| PUT | taxdirective | `api/v1/sellers/{}/fiscal-data` | `taxdirective-sellers-fiscal-data-put` | preview |
| GET | trust | `api/profile/sdrn:milanuncios.com:user:{}` | `trust-profile` | read |
| POST | trust | `api/v1/reports` | `trust-reports-post` | preview |
| GET | trust | `api/v1/users/{}/sales` | `trust-sales` | read |

## Excluded and unmapped

- unmapped `GET searchapi/v1/pages`: SEO service route (6351.df088e3f.js:1:9795); searchapi.gw.milanuncios.com answers 404 `404 page not found` (gateway default, not a service error) on 24/10, so the host serving it is unknown
- 185 bundle routes: Stream Chat SDK route table (vendor library bundled in 9415.js; chat i
- 12 bundle routes: staff back-office service (refunds, redeem, CMS pages, assessments); G
- 4 bundle routes: vendor / dynamic URL
- 4 bundle routes: internal pre-production host (not reachable from the public site)
- 2 bundle routes: non-milanuncios host or dynamic URL
- 1 bundle routes: third-party ad server (coches.net saitama)
- 1 bundle routes: retired route (absent from the 28/11 bundles; stats now classifieds-us
- 1 bundle routes: retired route (28/11 bundles list it only as a URL pattern in 1900.ce8

Chat routes are not in the route list (Stream Chat is a vendor SDK, `chat.stream-io-api.com`): the CLI uses channel query, message, read, hide, show, delete message, block, unblock and the blocked list, and the image and file upload; these are the operations the Messaging page's menu and composer offer (conversation menu: report, block, delete conversation = hide; composer: text and attachments of jpeg, png, gif, pdf).

## Rebuild

See [COVERAGE.md](../COVERAGE.md) for the commands. After the 15 Dec 2026 re-read of the web bundle (hosts resolved to `mock.invalid` in the new build's config, so the delta was taken on normalised paths) the routes the old inventory knew stay listed.


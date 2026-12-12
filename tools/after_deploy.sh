#!/usr/bin/env bash
# Run after the site is live, and again after every deploy that changes a page.
#
#   bash tools/after_deploy.sh           checks the live site the way search and AI crawlers reach it
#   bash tools/after_deploy.sh --ping    the same, then tells IndexNow (Bing and others) that the pages changed
#
# Needs: curl, and dist/ built by tools/build_dist.py (for the robots.txt comparison).
set -u
SITE="https://www.ashevilleviews.com"
cd "$(dirname "$0")/.."
fail=0
ok()   { printf '  ok    %s\n' "$1"; }
bad()  { printf '  FAIL  %s\n' "$1"; fail=1; }
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 30 "$@"; }

echo "1. Each crawler gets the pages (status 200, no challenge page)"
while IFS='|' read -r name agent; do
  for path in / /facts/; do
    c=$(code -A "$agent" "$SITE$path")
    [ "$c" = "200" ] && ok "$name $path" || bad "$name $path answered $c"
  done
done <<'AGENTS'
A browser|Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36
Googlebot|Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)
Bingbot|Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)
OAI-SearchBot|Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36; compatible; OAI-SearchBot/1.3; +https://openai.com/searchbot
ChatGPT-User|Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot
Claude-SearchBot|Mozilla/5.0 (compatible; Claude-SearchBot/1.0; +https://www.anthropic.com)
Claude-User|Mozilla/5.0 (compatible; Claude-User/1.0; +Claude-User@anthropic.com)
PerplexityBot|Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)
Perplexity-User|Mozilla/5.0 (compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)
AGENTS

echo "2. The facts are in the raw HTML (no script needed)"
home=$(curl -s --max-time 30 "$SITE/")
for words in "sleeps up to 19 guests" "flexible pricing" "get a quote" "4.94 out of 5 from 48 reviews" "properties.5seasonshomestays.com/29hopeview"; do
  printf '%s' "$home" | grep -q "$words" && ok "homepage says: $words" || bad "homepage does not say: $words"
done

echo "3. robots.txt is ours, untouched by the host"
live=$(curl -s --max-time 30 "$SITE/robots.txt")
if [ -f dist/robots.txt ] && [ "$live" = "$(cat dist/robots.txt)" ]; then ok "robots.txt matches dist/robots.txt"; else bad "robots.txt differs from dist/robots.txt (look for a block added by the host)"; fi
printf '%s' "$live" | grep -qi "cloudflare managed\|content-signal" && bad "robots.txt holds a block written by Cloudflare: set the three AI crawler policies to Allow" || ok "no host-written block in robots.txt"

echo "4. Nothing tells crawlers to stay away"
head=$(curl -s -I --max-time 30 "$SITE/")
printf '%s' "$head" | grep -qi "^x-robots-tag" && bad "the server sends an X-Robots-Tag header" || ok "no X-Robots-Tag header"
printf '%s' "$home" | grep -qi "noindex\|nosnippet" && bad "the homepage carries noindex or nosnippet" || ok "no noindex or nosnippet on the homepage"

echo "5. One address for each page"
c=$(code "$SITE/no-such-page-$(date +%s)");                 [ "$c" = "404" ] && ok "a made-up address answers 404" || bad "a made-up address answers $c (should be 404)"
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 30 "https://ashevilleviews.com/")
case "$loc" in "301 $SITE/"|"308 $SITE/") ok "ashevilleviews.com redirects to www";; *) bad "ashevilleviews.com answered: $loc (should redirect to $SITE/)";; esac
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 30 "$SITE/facts")
case "$loc" in 30?" $SITE/facts/") ok "/facts redirects to /facts/";; *) bad "/facts answered: $loc";; esac
c=$(code "$SITE/assets/img/photos/front-twilight-1600.jpg"); [ "$c" = "200" ] && ok "the share image loads" || bad "the share image answered $c"
c=$(code "$SITE/sitemap.xml");                               [ "$c" = "200" ] && ok "sitemap.xml loads" || bad "sitemap.xml answered $c"

if [ "${1:-}" = "--ping" ]; then
  echo "6. IndexNow"
  key=$(ls | grep -E '^[0-9a-f]{32}\.txt$' | head -1); key=${key%.txt}
  if [ -z "$key" ]; then bad "no IndexNow key file at the top level"; else
    c=$(code "$SITE/$key.txt"); [ "$c" = "200" ] && ok "the key file is reachable" || bad "the key file answered $c"
    for path in / /facts/; do
      c=$(code "https://api.indexnow.org/indexnow?url=$SITE$path&key=$key")
      case "$c" in 200|202) ok "IndexNow accepted $path ($c)";; *) bad "IndexNow answered $c for $path";; esac
    done
  fi
fi
[ "$fail" = "0" ] && echo "All live checks passed." || echo "Some live checks failed."
exit $fail

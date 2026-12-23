# Translation server

A small [Cloudflare Worker](https://developers.cloudflare.com/workers/) that translates text for the
web page with the open M2M100 model. It has no secret key and does not store texts.

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools/tree/main/server)

After deploying, put the address of the Worker in `SERVER` in `docs/index.html`. While `SERVER` is
empty, the page does not show the translation tab.

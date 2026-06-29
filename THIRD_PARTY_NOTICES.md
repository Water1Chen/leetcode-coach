# Third-party notices

## Python

LeetCode Coach is implemented using Python and its standard library. Python is
distributed under the Python Software Foundation License and related historical
licenses:

- https://docs.python.org/3/license.html
- https://www.python.org/psf/license/

Python itself is not bundled in this source repository.

## DeepSeek API

The application optionally calls an OpenAI-compatible API configured by the
user. The default endpoint is DeepSeek. DeepSeek's API documentation identifies
its API specification as MIT licensed. Use of the hosted API is separately
subject to DeepSeek's Open Platform Terms of Service:

- https://api-docs.deepseek.com/api/deepseek-api/
- https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html

No DeepSeek SDK or model weights are bundled.

## Problem statements

No third-party LeetCode problem statements or solution articles are bundled.
The application can load Markdown files supplied by the user. The original
development dataset came from the public `youngyangyang04/leetcode-master`
repository, whose README states that its articles are original and that
reproductions should attribute the source. Because no explicit repository-wide
LICENSE was found during the release audit, that dataset is intentionally
excluded from this distribution.

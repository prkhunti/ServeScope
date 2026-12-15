# Security Policy

ServeScope is alpha software. Security fixes target the current development version;
no long-term support or response-time commitment is offered.

Do not publish secrets, credentials, private endpoints, proprietary prompts, or private datasets in issues, pull requests, forks, screenshots, logs, benchmark outputs, or configuration files.

If you find a security issue, contact the maintainer directly through the contact channel listed on the [maintainer's GitHub profile](https://github.com/prkhunti). Please do not disclose security issues publicly before the maintainer has had a reasonable opportunity to review them.

The CLI sends prompts to the explicitly configured endpoint, potentially incurring
cost. Use only authorized targets. Reports omit credentials and response bodies
but retain endpoint/model identifiers and prompt hashes; review before sharing.

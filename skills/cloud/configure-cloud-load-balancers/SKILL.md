---
name: configure-cloud-load-balancers
description: Configure AWS, Google Cloud and Azure load balancers with matching timeouts, honest health checks and clean draining. Use on intermittent 502 or 504 errors, resets on idle connections, uneven traffic, targets flapping unhealthy, lost client IPs, or when choosing between layer 4 and layer 7. Not for in-cluster routing; see design-kubernetes-ingress-and-gateway-api.
license: MIT
metadata:
  subcategory: networking
  technologies: aws, gcp, azure, elastic load balancing
  stage: operate
  level: mid
  environment: cloud
  tools: curl, cloud cli
  outputs: load balancer configuration, timeout chain, health check endpoint
  related: design-kubernetes-ingress-and-gateway-api, run-services-on-ecs-fargate, manage-cloud-dns-and-cutovers, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Configure cloud load balancers

End state: every timer is longer on the far side than on the near side, health checks measure the instance itself, and removing a target loses no request.

## Decisions

| Need | Choose |
|---|---|
| Path or host routing, WAF, HTTP retries, TLS termination | Layer 7 (ALB, Google Application LB, Azure Application Gateway or Front Door) |
| Fixed IPs, non-HTTP protocols, very long connections, TLS passthrough | Layer 4 (NLB, Google passthrough or proxy Network LB, Azure Load Balancer) |
| Users on several continents, one address | Google global external Application LB, Front Door, or CloudFront/Global Accelerator in front of a regional one |

## Workflow

1. **Align keep-alive first.** The application must keep idle connections *longer* than the balancer. Otherwise it closes one just as a request arrives and the client sees 502 with nothing in the application log.

   | Balancer | Its timer | Set the application above |
   |---|---|---|
   | AWS ALB | 60 s idle by default | 65-75 s |
   | Google Application LB | 600 s backend keep-alive, fixed | 620 s |

   Node.js defaults to 5 s (`server.keepAliveTimeout`), Gunicorn to 2 s, so both fail behind an ALB untouched.
2. **Set the request timeout.** Google's backend service default is 30 seconds and applies to the whole response; it also cuts WebSockets on several balancer types. Raise it for streaming backends only.
3. **Make the health check local.** Return 200 when this process can serve. If the check queries a shared database, one slow database marks every target unhealthy at once.
4. **Drain on removal.** Set the deregistration delay just above your longest request (the ALB default is 300 s), and have the application keep serving for a few seconds after SIGTERM, since deregistration takes time to spread.
5. **Allow the probes in.** Google probes come from `130.211.0.0/22` and `35.191.0.0/16`; Azure's from `168.63.129.16`. A missing firewall rule looks like an application that is down.
6. **Forward the client address correctly.** Trust only the entries your own balancer appended to `X-Forwarded-For`, counting from the right. The left side is whatever the client sent.

## Pitfalls

- **ALB fails open.** If every target is unhealthy, it sends traffic to all of them. "Unhealthy but working" may be this, hiding a wrong check path.
- **Layer 4 balancers drop idle flows.** NLB forgets a TCP flow after 350 seconds by default (configurable from 60 to 6,000, but not for TLS listeners). Azure's default is 4 minutes, silently unless TCP reset is enabled. Use TCP keepalive on database and MQTT connections.
- **NLB with client IP preservation cannot hairpin.** A target calling its own balancer times out only when it is routed to itself, so the failure rate is about 1 in N.
- **Zonal imbalance.** With cross-zone balancing off, as is the NLB default, each zone gets an equal share whatever its target count.
- **HTTP/2 and gRPC stick to one target behind layer 4.** Scaling out has no effect until clients reconnect. Balance at layer 7 or limit connection age.
- **Azure Standard Load Balancer keeps established flows** after a probe fails. A sick instance continues to receive existing connections until your code closes them.
- **460 in ALB logs is the client giving up**, often because its timeout is shorter than yours. It is not a target failure.

## Verify

- Run a constant load at low rate per connection for an hour, with idle gaps near the keep-alive value. Expect no 502.
- Replace one target during load and count errors.
- In the access logs, compare `elb_status_code` with `target_status_code`. A `-` for the target means that the target never answered.
- Break the health endpoint on one instance. It leaves rotation within the configured interval × threshold.

## References

- [ALB troubleshooting](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-troubleshooting.html)
- [ALB target group health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)
- [Google external Application LB behaviour](https://docs.cloud.google.com/load-balancing/docs/https/request-distribution)
- [Azure Load Balancer TCP reset and idle timeout](https://learn.microsoft.com/en-us/azure/load-balancer/load-balancer-tcp-reset)

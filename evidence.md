# Pod Lens test record

19 December 2026, local kind 1.37.0 on Apple Silicon. Host-side checks observed CrashLoopBackOff and a BackOff event for crash. The client captured the terminated phase between restarts. The explicit CrashLoopBackOff waiting branch was tested with a fixture. The demo log printed "demo configuration missing" when checked separately. The client never read logs. The pull Pod showed ErrImagePull and later ImagePullBackOff. The scheduler reported insufficient CPU on pending.

Kubernetes authorization checks for the lab reader returned yes for get pod/crash, no for list secrets and no for delete pod/crash. Nine automated tests passed. Responses below are individual runs, not guarantees. The first answer incorrectly refers to an allocated node. The standalone answer suggests an invalid describe -o json option.

## Early scheduling answer before prompt revision

```text
Observed: {"terminated": false, "waiting": "Other", "restarts": 0, "exitCode": null, "oom": false, "placement": "cpu"}
MCP: Scheduling blocked. The scheduler reported insufficient CPU. Compare the CPU request with node allocatable CPU and existing requests.
Local model (verify independently): This Pod is stuck because the scheduler reported insufficient CPU, which means the node allocated for the Pod does not have enough available CPU resources to meet the requested CPU requirements. The Pod is currently waiting for the scheduler to find another node with sufficient CPU resources. To resolve the issue, you need to check if the requested CPU is higher than the node allocatable CPU and adjust the request to a lower value if necessary.
```

## Crash between restarts

```text
Observed: {"terminated": true, "waiting": "Other", "restarts": 4, "exitCode": 42, "oom": false, "placement": "other"}
MCP: The container has restarted and is now terminated with a nonzero exit code. Inspect the last run and entrypoint. Backoff is not confirmed.
Local model (verify independently): The container's restart after terminating, along with its nonzero exit code, suggests a failure in the container's execution. To determine what failed, I would inspect the container's last run and entrypoint to see if they match the expected behavior and resources.
```

## Image pull

```text
Observed: {"terminated": false, "waiting": "ImagePullBackOff", "restarts": 0, "exitCode": null, "oom": false, "placement": "other"}
MCP: Image pull failed. Check the image repository, tag, registry reachability and pull credentials. The status alone cannot distinguish them.
Local model (verify independently): Based on the observation that the container is waiting for ImagePullBackOff, and the assessment that the image pull failed, one thing to check is the reachability of the image repository.
```

## Scheduling after prompt revision

```text
Observed: {"terminated": false, "waiting": "Other", "restarts": 0, "exitCode": null, "oom": false, "placement": "cpu"}
MCP: Scheduling blocked. The scheduler reported insufficient CPU. Compare the CPU request with node allocatable CPU and existing requests.
Local model (verify independently): The scheduler was unable to schedule the pod because the requested CPU is higher than the available allocatable CPU on the nodes.

One thing to check is the node's allocatable CPU and existing requests to ensure there is sufficient CPU available for the pod.
```

## Standalone prompt replay

```text
**Observations:**

* The Pod is Pending with a Reason of Unschedulable and a reported Insufficient cpu.
* The scheduler reported Insufficient cpu, indicating that the node does not have sufficient CPU resources to run the Pod.
* PodScheduled is False, which means the scheduler is not able to schedule the Pod.

**Assumptions:**

* The Pod's CPU requirements are higher than the available CPU resources on the node.
* The node's CPU resources are not sufficient to meet the Pod's CPU requirements.

**Read-only Check:**

1. Check the node's CPU resources and the Pod's CPU requirements using `kubectl get node <node-name> -o json` and `kubectl describe pod <pod-name> -o json`.

This will give you an idea of the available CPU resources on the node and the CPU requirements of the Pod. You can then use this information to diagnose the issue.
```

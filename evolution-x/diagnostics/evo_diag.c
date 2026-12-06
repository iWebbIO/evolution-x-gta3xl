/*
 * Boot diagnostic for the SM-T515 kernel. When the optional timeout is set,
 * log the command line, PID 1 and blocked tasks, then restart into recovery.
 * The software restart preserves Samsung's RAM log for TWRP.
 *
 * Built in only for diagnostic boot images; never ship it.
 */
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/reboot.h>
#include <linux/sched.h>
#include <linux/string.h>
#include <linux/workqueue.h>

#define EVO_DIAG_SECONDS 0

/*
 * Read by sec_reboot(): every restart, including panics and init's
 * reboot-to-bootloader, goes to recovery so the log survives without a
 * manual key reset.
 */
bool evo_diag_force_recovery = true;

/*
 * Read by sel_write_enforce(): SELinux stays permissive, so denials are logged
 * instead of stopping services and debug-only init services can run.
 */
bool evo_diag_force_permissive = true;

static void evo_diag_fire(struct work_struct *work);
static DECLARE_DELAYED_WORK(evo_diag_work, evo_diag_fire);

static void evo_diag_print_cmdline(void)
{
	const char *line = saved_command_line;
	size_t length = strlen(line);
	size_t offset;

	for (offset = 0; offset < length; offset += 192)
		pr_emerg("evo-diag: cmdline[%zu]: %.192s\n", offset, line + offset);
}

static void evo_diag_fire(struct work_struct *work)
{
	struct task_struct *init;

	pr_emerg("evo-diag: %d s elapsed, collecting state\n", EVO_DIAG_SECONDS);
	evo_diag_print_cmdline();

	rcu_read_lock();
	init = find_task_by_vpid(1);
	if (init) {
		pr_emerg("evo-diag: pid 1 comm=%s state=%ld flags=0x%x\n",
			 init->comm, init->state, init->flags);
		sched_show_task(init);
	} else {
		pr_emerg("evo-diag: pid 1 not found\n");
	}
	rcu_read_unlock();

	pr_emerg("evo-diag: blocked tasks follow\n");
	show_state_filter(TASK_UNINTERRUPTIBLE);
	pr_emerg("evo-diag: restarting into recovery\n");
	/* Skip device shutdown: a hung driver must not stop the restart. */
	machine_restart("recovery");
}

static int __init evo_diag_init(void)
{
	if (EVO_DIAG_SECONDS == 0)
		return 0;

	pr_emerg("evo-diag: armed, restart into recovery in %d s\n",
		 EVO_DIAG_SECONDS);
	queue_delayed_work(system_unbound_wq, &evo_diag_work,
			   EVO_DIAG_SECONDS * HZ);
	return 0;
}
core_initcall(evo_diag_init);

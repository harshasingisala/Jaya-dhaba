import React, { useState, useEffect } from 'react';
import {
  CreditCard,
  Zap,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Sparkles,
  Layers,
  Users,
  Store,
  ArrowUpRight,
  ShieldCheck,
  ToggleLeft,
  ToggleRight,
  Check,
  ChevronRight,
  Calendar,
  Clock
} from 'lucide-react';
import { api } from '../../../api';

export default function SubscriptionBilling() {
  const [loading, setLoading] = useState(false);
  const [plans, setPlans] = useState([]);
  const [currentPlan, setCurrentPlan] = useState(null);
  const [subscription, setSubscription] = useState(null);
  const [usageData, setUsageData] = useState(null);
  const [featureFlags, setFeatureFlags] = useState([]);
  const [billingCycle, setBillingCycle] = useState('monthly');
  const [feedback, setFeedback] = useState(null);
  const [upgradingTier, setUpgradingTier] = useState(null);

  const loadBillingData = async () => {
    setLoading(true);
    try {
      const [plansRes, subRes, usageRes, flagsRes] = await Promise.allSettled([
        api.getSaasPlans(),
        api.getTenantSubscription(),
        api.getSubscriptionUsage(),
        api.getFeatureFlags(),
      ]);

      if (plansRes.status === 'fulfilled' && plansRes.value?.plans) {
        setPlans(plansRes.value.plans);
      }
      if (subRes.status === 'fulfilled') {
        setCurrentPlan(subRes.value?.plan || null);
        setSubscription(subRes.value?.subscription || null);
        if (subRes.value?.subscription?.billing_cycle) {
          setBillingCycle(subRes.value.subscription.billing_cycle);
        }
      }
      if (usageRes.status === 'fulfilled' && usageRes.value?.usage) {
        setUsageData(usageRes.value.usage);
      }
      if (flagsRes.status === 'fulfilled' && flagsRes.value?.feature_flags) {
        setFeatureFlags(flagsRes.value.feature_flags);
      }
    } catch (err) {
      console.error('Error loading subscription billing data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBillingData();
  }, []);

  const handleUpgrade = async (tierCode) => {
    setUpgradingTier(tierCode);
    try {
      const res = await api.updateTenantSubscription(tierCode, billingCycle);
      setFeedback({
        type: 'success',
        message: `Plan updated to ${tierCode.toUpperCase()} successfully!`,
      });
      loadBillingData();
    } catch (err) {
      setFeedback({
        type: 'error',
        message: err?.message || 'Failed to update subscription',
      });
    } finally {
      setUpgradingTier(null);
    }
  };

  const handleCancelAtPeriodEnd = async () => {
    if (!window.confirm('Are you sure you want to cancel renewal? You will retain access until the current period ends.')) return;
    try {
      await api.cancelTenantSubscription();
      setFeedback({
        type: 'success',
        message: 'Subscription marked to cancel at end of billing cycle.',
      });
      loadBillingData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to update subscription' });
    }
  };

  const handleToggleFlag = async (flagKey, currentVal) => {
    try {
      await api.setFeatureFlag(flagKey, !currentVal);
      setFeedback({
        type: 'success',
        message: `Feature ${flagKey} ${!currentVal ? 'enabled' : 'disabled'} for tenant.`,
      });
      loadBillingData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to toggle flag' });
    }
  };

  const activeTierCode = currentPlan?.tier_code?.toLowerCase() || 'starter';

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-200 dark:border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-gray-900 dark:text-white">
              SaaS Subscription & Quota Governance
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              Phase 4.12
            </span>
          </div>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            Manage multi-tenant commercial plan tiers, quota enforcement limits, and feature flags.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadBillingData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium rounded-lg border border-gray-300 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800 text-gray-700 dark:text-gray-200 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Feedback Banner */}
      {feedback && (
        <div
          className={`p-4 rounded-lg flex items-center justify-between text-sm ${
            feedback.type === 'error'
              ? 'bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:text-rose-300 border border-rose-200 dark:border-rose-900'
              : 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-900'
          }`}
        >
          <div className="flex items-center gap-2">
            {feedback.type === 'error' ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
            <span>{feedback.message}</span>
          </div>
          <button onClick={() => setFeedback(null)} className="text-xs underline font-medium">
            Dismiss
          </button>
        </div>
      )}

      {/* Current Subscription Status Banner */}
      <div className="rounded-2xl border border-gray-200 dark:border-gray-800 bg-gradient-to-r from-gray-50 via-white to-gray-50 dark:from-gray-900/60 dark:via-gray-950 dark:to-gray-900/60 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                Current Plan Tier
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-900/50 dark:text-indigo-300">
                {currentPlan ? currentPlan.name : 'Starter Plan'}
              </span>
              <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 capitalize">
                {subscription ? subscription.status : 'Active'}
              </span>
            </div>

            <p className="text-sm text-gray-600 dark:text-gray-300">
              Billing Cadence:{' '}
              <span className="font-semibold text-gray-900 dark:text-white capitalize">
                {subscription?.billing_cycle || billingCycle}
              </span>{' '}
              • Renewing on:{' '}
              <span className="font-medium text-gray-900 dark:text-white">
                {subscription?.current_period_end
                  ? new Date(subscription.current_period_end).toLocaleDateString()
                  : 'Automatic monthly renewal'}
              </span>
            </p>

            {subscription?.cancel_at_period_end && (
              <p className="text-xs text-rose-600 dark:text-rose-400 font-semibold flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5" />
                Scheduled for cancellation at end of current period.
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {subscription && !subscription.cancel_at_period_end && (
              <button
                onClick={handleCancelAtPeriodEnd}
                className="px-3 py-1.5 text-xs font-medium rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 border border-rose-200 dark:border-rose-900"
              >
                Cancel Renewal
              </button>
            )}
            <a
              href="#pricing-matrix"
              className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm"
            >
              <Zap className="w-4 h-4" />
              Upgrade Plan
            </a>
          </div>
        </div>
      </div>

      {/* Quota & Usage Meters */}
      <div className="space-y-3">
        <h2 className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <Layers className="w-5 h-5 text-indigo-600" />
          Monthly Quota Consumption & Usage Meters
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            {
              id: 'orders',
              label: 'Monthly Orders Placed',
              used: usageData?.orders?.used || 0,
              limit: usageData?.orders?.limit || (currentPlan?.max_monthly_orders || 1500),
              percent: usageData?.orders?.percent || 0,
              icon: Zap,
            },
            {
              id: 'outlets',
              label: 'Active Outlets Provisioned',
              used: usageData?.outlets?.used || 1,
              limit: usageData?.outlets?.limit || (currentPlan?.max_outlets || 1),
              percent: usageData?.outlets?.percent || 0,
              icon: Store,
            },
            {
              id: 'staff',
              label: 'Active Staff Accounts',
              used: usageData?.staff?.used || 1,
              limit: usageData?.staff?.limit || (currentPlan?.max_staff_accounts || 10),
              percent: usageData?.staff?.percent || 0,
              icon: Users,
            },
          ].map((m) => {
            const Icon = m.icon;
            const isNearLimit = m.percent >= 80;
            const isExceeded = m.percent >= 99;
            return (
              <div
                key={m.id}
                className="p-5 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-gray-500 dark:text-gray-400">{m.label}</span>
                  <Icon className="w-4 h-4 text-indigo-500" />
                </div>

                <div className="flex items-baseline justify-between">
                  <span className="text-2xl font-black text-gray-900 dark:text-white">
                    {m.used.toLocaleString()}
                  </span>
                  <span className="text-xs text-gray-400">
                    of {m.limit.toLocaleString()} limit
                  </span>
                </div>

                <div className="w-full bg-gray-100 dark:bg-gray-800 h-2.5 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      isExceeded
                        ? 'bg-rose-500'
                        : isNearLimit
                        ? 'bg-amber-500'
                        : 'bg-indigo-600'
                    }`}
                    style={{ width: `${Math.min(100, m.percent)}%` }}
                  />
                </div>

                <div className="flex items-center justify-between text-[11px] text-gray-500">
                  <span>{m.percent}% consumed</span>
                  {isNearLimit && (
                    <span className="text-amber-600 dark:text-amber-400 font-semibold">Near limit</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Plan Matrix */}
      <div id="pricing-matrix" className="space-y-4 pt-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <CreditCard className="w-5 h-5 text-indigo-600" />
              SaaS Commercial Tiers
            </h2>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Upgrade seamlessly to unlock multi-outlet operations, central kitchen workflows, and developer APIs.
            </p>
          </div>

          {/* Billing Cycle Switch */}
          <div className="inline-flex items-center p-1 bg-gray-100 dark:bg-gray-800 rounded-lg text-xs font-semibold">
            <button
              onClick={() => setBillingCycle('monthly')}
              className={`px-3 py-1.5 rounded-md transition-colors ${
                billingCycle === 'monthly'
                  ? 'bg-white dark:bg-gray-900 text-gray-900 dark:text-white shadow-sm'
                  : 'text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
              }`}
            >
              Monthly Billing
            </button>
            <button
              onClick={() => setBillingCycle('annual')}
              className={`px-3 py-1.5 rounded-md transition-colors flex items-center gap-1 ${
                billingCycle === 'annual'
                  ? 'bg-white dark:bg-gray-900 text-gray-900 dark:text-white shadow-sm'
                  : 'text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
              }`}
            >
              Annual Billing
              <span className="px-1.5 py-0.5 rounded text-[10px] bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                15% off
              </span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {(plans.length > 0 ? plans : [
            {
              tier_code: 'starter',
              name: 'Starter Plan',
              price_monthly: 2499,
              price_annual: 24990,
              max_outlets: 1,
              max_staff_accounts: 10,
              max_monthly_orders: 1500,
              features: ['pos_billing', 'thermal_printing', 'qr_ordering', 'basic_reports', 'inventory_basics'],
            },
            {
              tier_code: 'growth',
              name: 'Growth Plan',
              price_monthly: 6999,
              price_annual: 69990,
              max_outlets: 5,
              max_staff_accounts: 50,
              max_monthly_orders: 25000,
              features: ['pos_billing', 'thermal_printing', 'qr_ordering', 'basic_reports', 'inventory_basics', 'omnichannel_sync', 'recipe_cogs', 'kds_multistation', 'loyalty_crm'],
            },
            {
              tier_code: 'enterprise',
              name: 'Enterprise Plan',
              price_monthly: 19999,
              price_annual: 199990,
              max_outlets: 999,
              max_staff_accounts: 999,
              max_monthly_orders: 999999,
              features: ['pos_billing', 'thermal_printing', 'qr_ordering', 'basic_reports', 'inventory_basics', 'omnichannel_sync', 'recipe_cogs', 'kds_multistation', 'loyalty_crm', 'developer_api', 'central_kitchen', 'inter_outlet_transfers', 'franchise_royalty', 'white_label', 'jaya_ai_briefings', 'fraud_detection_ai'],
            },
          ]).map((plan) => {
            const isCurrent = activeTierCode === plan.tier_code.toLowerCase();
            const price = billingCycle === 'annual' ? plan.price_annual : plan.price_monthly;
            return (
              <div
                key={plan.tier_code}
                className={`rounded-2xl p-6 border transition-all flex flex-col justify-between ${
                  isCurrent
                    ? 'border-indigo-600 ring-2 ring-indigo-600/20 bg-white dark:bg-gray-900 shadow-md'
                    : 'border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm hover:border-gray-300'
                }`}
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-lg text-gray-900 dark:text-white">{plan.name}</h3>
                    {isCurrent && (
                      <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-700 dark:bg-indigo-900/60 dark:text-indigo-300">
                        Current Plan
                      </span>
                    )}
                  </div>

                  <div>
                    <div className="flex items-baseline gap-1">
                      <span className="text-3xl font-black text-gray-900 dark:text-white">
                        ₹{Number(price).toLocaleString()}
                      </span>
                      <span className="text-xs text-gray-500">
                        /{billingCycle === 'annual' ? 'yr' : 'mo'}
                      </span>
                    </div>
                    <p className="text-[11px] text-gray-400 mt-0.5">Plus applicable GST</p>
                  </div>

                  <div className="pt-2 border-t border-gray-100 dark:border-gray-800 space-y-2 text-xs">
                    <div className="flex items-center justify-between text-gray-600 dark:text-gray-300">
                      <span>Max Outlets:</span>
                      <span className="font-semibold text-gray-900 dark:text-white">{plan.max_outlets}</span>
                    </div>
                    <div className="flex items-center justify-between text-gray-600 dark:text-gray-300">
                      <span>Monthly Orders:</span>
                      <span className="font-semibold text-gray-900 dark:text-white">{plan.max_monthly_orders.toLocaleString()}</span>
                    </div>
                    <div className="flex items-center justify-between text-gray-600 dark:text-gray-300">
                      <span>Staff Accounts:</span>
                      <span className="font-semibold text-gray-900 dark:text-white">{plan.max_staff_accounts}</span>
                    </div>
                  </div>

                  <div className="pt-3 border-t border-gray-100 dark:border-gray-800 space-y-2">
                    <span className="text-xs font-bold text-gray-700 dark:text-gray-300 uppercase tracking-wider">
                      Included Capabilities
                    </span>
                    <div className="space-y-1.5">
                      {(plan.features || []).slice(0, 7).map((feat) => (
                        <div key={feat} className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-300">
                          <Check className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                          <span className="font-mono text-[11px]">{feat}</span>
                        </div>
                      ))}
                      {(plan.features || []).length > 7 && (
                        <p className="text-[11px] text-indigo-600 dark:text-indigo-400 font-medium pl-5">
                          + {(plan.features || []).length - 7} more enterprise capabilities
                        </p>
                      )}
                    </div>
                  </div>
                </div>

                <div className="pt-6">
                  {isCurrent ? (
                    <button
                      disabled
                      className="w-full py-2.5 rounded-lg text-sm font-semibold bg-gray-100 dark:bg-gray-800 text-gray-400 cursor-default"
                    >
                      Active Plan
                    </button>
                  ) : (
                    <button
                      onClick={() => handleUpgrade(plan.tier_code)}
                      disabled={upgradingTier === plan.tier_code}
                      className="w-full py-2.5 rounded-lg text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm transition-colors flex items-center justify-center gap-1.5"
                    >
                      {upgradingTier === plan.tier_code ? (
                        <RefreshCw className="w-4 h-4 animate-spin" />
                      ) : (
                        <>
                          <span>Switch to {plan.name}</span>
                          <ArrowUpRight className="w-4 h-4" />
                        </>
                      )}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Feature Flags & Granular Overrides */}
      <div className="space-y-4 pt-4 border-t border-gray-200 dark:border-gray-800">
        <div>
          <h2 className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-indigo-600" />
            Tenant Feature Toggles & Granular Overrides
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400">
            Tenant-level overrides take precedence over the subscription tier entitlement for customized deployments.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {featureFlags.map((flag) => (
            <div
              key={flag.flag_key}
              className="p-3.5 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm flex items-center justify-between gap-4"
            >
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-gray-900 dark:text-gray-100">
                    {flag.flag_key}
                  </span>
                  <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                    flag.source === 'tenant_override'
                      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                      : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400'
                  }`}>
                    {flag.source === 'tenant_override' ? 'Tenant Override' : 'Plan Entitled'}
                  </span>
                </div>
                <p className="text-[11px] text-gray-500">
                  {flag.in_plan ? 'Included in base plan' : 'Requires higher tier or override'}
                </p>
              </div>

              <button
                onClick={() => handleToggleFlag(flag.flag_key, flag.is_enabled)}
                className="p-1 rounded-lg text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white transition-colors"
                title="Toggle Override"
              >
                {flag.is_enabled ? (
                  <ToggleRight className="w-7 h-7 text-indigo-600" />
                ) : (
                  <ToggleLeft className="w-7 h-7 text-gray-400" />
                )}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

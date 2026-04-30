<script lang="ts">
	import Info from '$lib/components/icons/Info.svelte';

	export let content = '';
</script>

<div class="flex my-2 gap-2.5 border px-4 py-3 border-yellow-600/10 bg-yellow-600/10 rounded-lg">
	<div class=" self-start mt-0.5">
		<Info className="size-5 text-yellow-700 dark:text-yellow-400" />
	</div>

	<div class=" self-center text-sm">
		{#if typeof content === 'string'}
			{content}
		{:else if typeof content === 'object' && content !== null}
			{#if content?.message}
				{content.message}
			{:else if content?.detail}
				{content.detail}
			{:else}
				{JSON.stringify(content)}
			{/if}
		{:else}
			{JSON.stringify(content)}
		{/if}
	</div>
</div>

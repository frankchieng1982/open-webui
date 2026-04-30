<script lang="ts">
	import dayjs from '$lib/dayjs';
	import duration from 'dayjs/plugin/duration';
	import relativeTime from 'dayjs/plugin/relativeTime';

	dayjs.extend(duration);
	dayjs.extend(relativeTime);

	import { getContext } from 'svelte';
	const i18n = getContext('i18n');

	import { capitalizeFirstLetter, formatFileSize } from '$lib/utils';

	import { WEBUI_BASE_URL } from '$lib/constants';

	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import DocumentPage from '$lib/components/icons/DocumentPage.svelte';
	import XMark from '$lib/components/icons/XMark.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	export let knowledge = null;
	export let selectedFileId = null;
	export let files = [];

	export let onClick = (fileId) => {};
	export let onDelete = (fileId) => {};

	function getEmbeddingStatus(file: any): string {
		const data = file?.data || {};
		const status = data.embedding_status || data.status;
		if (status === 'completed') {
			return 'completed';
		} else if (status === 'failed') {
			return 'failed';
		} else if (file?.status === 'uploading') {
			return 'processing';
		}
		return 'unknown';
	}

	function getChunkCount(file: any): number | null {
		const data = file?.data || {};
		return data.chunk_count ?? null;
	}

	function getLastError(file: any): string | null {
		const data = file?.data || {};
		return data.last_error ?? null;
	}

	function getLastProcessedAt(file: any): number | null {
		const data = file?.data || {};
		return data.last_processed_at ?? null;
	}
</script>

<div class=" max-h-full flex flex-col w-full gap-[0.5px]">
	{#each files as file (file?.id ?? file?.itemId ?? file?.tempId)}
		{@const embeddingStatus = getEmbeddingStatus(file)}
		{@const chunkCount = getChunkCount(file)}
		{@const lastError = getLastError(file)}
		{@const lastProcessedAt = getLastProcessedAt(file)}

		<div
			class=" flex cursor-pointer w-full px-1.5 py-0.5 bg-transparent dark:hover:bg-gray-850/50 hover:bg-white rounded-xl transition {selectedFileId
				? ''
				: 'hover:bg-gray-100 dark:hover:bg-gray-850'} {embeddingStatus === 'failed'
				? 'border-l-2 border-red-500'
				: ''} {embeddingStatus === 'completed' ? 'border-l-2 border-green-500' : ''}"
		>
			<div class="flex items-center">
				{#if file?.status !== 'uploading'}
					<Tooltip content={$i18n.t('Open file')}>
						<button
							class="p-1 rounded-full hover:bg-gray-100 dark:hover:bg-gray-850 transition"
							type="button"
							on:click={() => {
								let fileId = file?.id ?? file?.tempId;
								window.open(`${WEBUI_BASE_URL}/api/v1/files/${fileId}/content`, '_blank');
							}}
						>
							<DocumentPage className="size-3.5" />
						</button>
					</Tooltip>
				{:else}
					<Spinner className="size-3.5" />
				{/if}
			</div>

			<button
				class="relative group flex items-center gap-1 rounded-xl p-2 text-left flex-1 justify-between"
				type="button"
				on:click={async () => {
					console.log(file);
					onClick(file?.id ?? file?.tempId);
				}}
			>
				<div class="">
					<div class="flex gap-2 items-center line-clamp-1">
						<div class="line-clamp-1 text-sm">
							{file?.name ?? file?.meta?.name}
							{#if file?.meta?.size}
								<span class="text-xs text-gray-500">{formatFileSize(file?.meta?.size)}</span>
							{/if}
						</div>
					</div>

					<div class="flex gap-2 items-center text-xs">
						{#if chunkCount !== null}
							<Tooltip content={`${chunkCount} chunks`}>
								<span class="text-gray-500">
									{chunkCount} {chunkCount === 1 ? 'chunk' : 'chunks'}
								</span>
							</Tooltip>
						{/if}

						{#if embeddingStatus === 'completed'}
							<Tooltip content="Embedding completed successfully">
								<span class="text-green-600 dark:text-green-400 flex items-center gap-1">
									<svg class="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
										<path
											fill-rule="evenodd"
											d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
											clip-rule="evenodd"
										/>
									</svg>
									Ready
								</span>
							</Tooltip>
						{:else if embeddingStatus === 'failed'}
							<Tooltip
								content={lastError
									? `Embedding failed: ${lastError}`
									: 'Embedding failed'}
							>
								<span class="text-red-600 dark:text-red-400 flex items-center gap-1">
									<svg class="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
										<path
											fill-rule="evenodd"
											d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z"
											clip-rule="evenodd"
										/>
									</svg>
									Failed
								</span>
							</Tooltip>
						{:else if embeddingStatus === 'processing'}
							<Tooltip content="Processing...">
								<span class="text-yellow-600 dark:text-yellow-400 flex items-center gap-1">
									<Spinner className="size-3" />
									Processing
								</span>
							</Tooltip>
						{:else}
							<Tooltip content="Status unknown">
								<span class="text-gray-500 flex items-center gap-1">
									<svg class="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
										<path
											fill-rule="evenodd"
											d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
											clip-rule="evenodd"
										/>
									</svg>
									Unknown
								</span>
							</Tooltip>
						{/if}
					</div>

					{#if lastError}
						<div class="text-xs text-red-600 dark:text-red-400 mt-1 line-clamp-1">
							Error: {lastError}
						</div>
					{/if}
				</div>

				<div class="flex items-center gap-2 shrink-0">
					{#if lastProcessedAt}
						<Tooltip content={dayjs(lastProcessedAt * 1000).format('LLLL')}>
							<div class="text-xs text-gray-500">
								{dayjs(lastProcessedAt * 1000).fromNow()}
							</div>
						</Tooltip>
					{:else if file?.updated_at}
						<Tooltip content={dayjs(file.updated_at * 1000).format('LLLL')}>
							<div>
								{dayjs(file.updated_at * 1000).fromNow()}
							</div>
						</Tooltip>
					{/if}

					{#if file?.user}
						<Tooltip
							content={file?.user?.email ?? $i18n.t('Deleted User')}
							className="flex shrink-0"
							placement="top-start"
						>
							<div class="shrink-0 text-gray-500">
								{$i18n.t('By {{name}}', {
									name: capitalizeFirstLetter(
										file?.user?.name ?? file?.user?.email ?? $i18n.t('Deleted User')
									)
								})}
							</div>
						</Tooltip>
					{/if}
				</div>
			</button>

			{#if knowledge?.write_access}
				<div class="flex items-center">
					<Tooltip content={$i18n.t('Delete')}>
						<button
							class="p-1 rounded-full hover:bg-gray-100 dark:hover:bg-gray-850 transition"
							type="button"
							on:click={() => {
								onDelete(file?.id ?? file?.tempId);
							}}
						>
							<XMark />
						</button>
					</Tooltip>
				</div>
			{/if}
		</div>
	{/each}
</div>

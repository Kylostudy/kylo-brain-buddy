import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Master} from './Master';
import {sceneAt} from './timing';
import type {MasterProps} from './theme';

const defaults: MasterProps = {topic:'tortes-egyenlet', sceneFrames:[167,118,481,348], goldStart:766, blackStart:1054, dogAsset:'brand/kylo-dog.png',
  subtitles:[], title:['Felvételi matek', 'Törtes egyenlet'], commentQuestion:''};
function Root() {
  return <Composition id="SchoolSituations" component={Master} width={1080} height={1920} fps={30}
    durationInFrames={1114} defaultProps={defaults} calculateMetadata={({props}) => {
      sceneAt(0, props.sceneFrames);
      return {durationInFrames: props.sceneFrames.reduce((a, b) => a + b, 0), props};
    }}/>;
}
registerRoot(Root);
